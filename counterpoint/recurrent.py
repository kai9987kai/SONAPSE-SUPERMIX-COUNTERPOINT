"""Ordinary supervised unidirectional GRU and explicit float/int8 weight streams."""
from struct import pack, unpack_from
import numpy as np
import torch
from torch import nn
from .benchmark import trace
from .refine import probes


class Student(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.gru = nn.GRU(13, width, batch_first=True)
        self.readout = nn.Linear(width, 4)

    def forward(self, tokens):
        encoded = nn.functional.one_hot(tokens, 13).float()
        hidden, _ = self.gru(encoded)
        return self.readout(hidden)


def inputs(words):
    width = max(map(len, words))
    x = np.zeros((len(words), width), dtype=np.int64)
    for i, w in enumerate(words):
        x[i, :len(w)] = np.frombuffer(w, dtype=np.uint8)
    return torch.from_numpy(x)


def train(words, seed, width, steps):
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    model = Student(width)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.022)
    # Alternate short supervision with longer delays. Zero-weight padding is
    # strictly to the right, with no bidirectional path to scored positions.
    batches = []
    for cohort in (probes(), words):
        x = inputs(cohort)
        y = inputs([trace(w) for w in cohort])
        end = torch.tensor(list(map(len, cohort)))[:, None] - 1
        t = torch.arange(x.shape[1])
        weights = (t <= end).float() + 5 * (t == end).float()
        batches.append((x, y, weights))
    loss_log = []
    for i in range(steps):
        x, y, weights = batches[i % 2]
        idx = torch.randint(len(x), (48,))
        out = model(x[idx])
        loss = nn.functional.cross_entropy(out.transpose(1, 2), y[idx], reduction="none")
        loss = (loss * weights[idx]).sum() / weights[idx].sum()
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1)
        optimizer.step()
        if i % 50 == 0 or i == steps - 1:
            loss_log.append([i + 1, float(loss.detach())])
    return model.eval(), loss_log


@torch.inference_mode()
def predict(model, words):
    results = []
    for i in range(0, len(words), 128):
        batch = words[i:i + 128]
        y = model(inputs(batch)).argmax(2).numpy().astype("u1")
        results.extend(row[:len(w)].tobytes() for row, w in zip(y, batch))
    return results


def dump(model, quantized):
    body = bytearray(pack("<4sBB", b"GRU1", model.gru.hidden_size, int(quantized)))
    for param in model.parameters():
        a = param.detach().numpy()
        if quantized:
            scale = np.float32(max(abs(a).max() / 127, 1e-12))
            body += pack("<f", scale) + np.rint(a / scale).clip(-127, 127).astype("i1").tobytes()
        else:
            body += a.astype("<f4").tobytes()
    return bytes(body)


def load(data):
    if len(data) < 6 or data[:4] != b"GRU1" or data[4] == 0 or data[5] > 1:
        raise ValueError("bad GRU header")
    result = Student(data[4])
    at = 6
    with torch.no_grad():
        for p in result.parameters():
            scale = 1
            if data[5]:
                scale, = unpack_from("<f", data, at)
                at += 4
            a = np.frombuffer(data, "i1" if data[5] else "<f4", p.numel(), at)
            at += a.nbytes
            p.copy_(torch.from_numpy((a.astype(np.float32) * scale).reshape(p.shape)))
    if at != len(data):
        raise ValueError("trailing GRU weights")
    return result.eval()
