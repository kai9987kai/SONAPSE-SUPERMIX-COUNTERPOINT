"""All-tick scoring with unsigned first-error offsets. Word 65535 means clean."""
import numpy as np

from challenge.domain import IDLE, trace
from challenge.measure import METRICS
from frontier.cohort import _FIRST, _ERRORS


class Batch:
    """Precompute a reusable dictionary of four-event blocks for independent histories."""
    def __init__(self, groups):
        if not groups or any(len(g["words"]) != 2 for g in groups):
            raise ValueError("expected pairs of histories")
        self.cells = {}
        for c in dict.fromkeys(g["cell"] for g in groups):
            self.cells[c] = np.array([i for i, g in enumerate(groups) if g["cell"] == c])
        words = [w for g in groups for w in g["words"]]
        lengths = np.array([len(w) for w in words])
        if lengths.min() < 1 or lengths.max() > 65535:
            raise ValueError("expected 1 to 65535 ticks per history")
        self.lengths = lengths.reshape(-1, 2)
        self.index = (lengths - 1) // 4, np.arange(len(words))
        self.shift = (((lengths - 1) % 4) * 2).astype(np.uint8)
        width = 4 * ((lengths.max() + 3) // 4)
        x = np.full((len(words), width), IDLE, np.uint8)
        y = np.zeros_like(x)
        for i, w in enumerate(words):
            y[i, :len(w)] = np.frombuffer(trace(w), dtype=np.uint8)
            x[i, :len(w)] = w
        self.truth = y[np.arange(len(words)), lengths-1].reshape(-1, 2)
        # Each 32-bit value encodes four event bytes. Viewing and restoring on
        # the same host makes dictionary order irrelevant to endianness.
        unique, codes = np.unique(x.view(np.uint32).ravel(), return_inverse=True)
        del x
        self.blocks = unique.view(np.uint8).reshape(-1, 4).T.copy()
        self.codes = codes.reshape(len(words), -1).T.astype(np.int32, order="C")
        self.expected = (y.reshape(len(words), -1, 4) <<
                         np.arange(0, 8, 2, dtype=np.uint8)).sum(2, dtype=np.uint8).T.copy()
        valid = (lengths - np.arange(0, width, 4)[:, None]).clip(0, 4)
        self.mask = ((1 << (valid * 2)) - 1).astype(np.uint8)

    def _compile(self, rows):
        """Map (entry state, block) to next dictionary offset and four outputs."""
        data = np.asarray(rows)
        if (data.ndim != 3 or data.shape[1:] != (13, 2) or not 1 <= len(data) <= 256 or
                data.dtype.kind not in "iu" or data.min() < 0 or
                data[:, :, 0].max() >= len(data) or data[:, :, 1].max() > 3):
            raise ValueError("invalid controller")
        data = data.astype(np.int32, copy=False)
        transitions = (data[:, :, 0] << 2) | data[:, :, 1]
        state = np.arange(len(data), dtype=np.int32)[:, None]
        actions = 0
        for k, events in enumerate(self.blocks):
            edge = transitions[state, events]
            actions = actions | ((edge & 3) << (k * 2))
            state = edge >> 2
        return (((state * self.blocks.shape[1]) << 8) | actions).ravel()

    def score(self, rows):
        lookup = self._compile(rows)
        pred = np.empty_like(self.expected)
        offset = 0
        for i, codes in enumerate(self.codes):
            packed = lookup[offset + codes]
            pred[i] = packed
            offset = packed >> 8
        answers = ((pred[self.index] >> self.shift) & 3).reshape(-1, 2)
        diff = (pred ^ self.expected) & self.mask
        # With no errors argmax returns block zero, for which _FIRST[0] is -1.
        earliest = (diff != 0).argmax(axis=0)
        first = (4 * earliest + _FIRST[diff[earliest, self.index[1]]]).reshape(-1, 2)
        mistakes = _ERRORS[diff].sum(axis=0).reshape(-1, 2)
        correct = answers == self.truth
        totals = np.stack((correct.all(1), (first == -1).all(1), correct.sum(1),
                           (correct & (self.truth == 3)).sum(1), (self.truth == 3).sum(1),
                           ((~correct) & (answers == 3)).sum(1),
                           (self.lengths - mistakes.astype(np.int64)).sum(1),
                           self.lengths.sum(1)), axis=1)
        scores = {c: dict(groups=len(ids), **dict(zip(METRICS, totals[ids].sum(0).tolist())))
                  for c, ids in self.cells.items()}
        return scores, np.stack((answers, first), axis=2).astype("<u2")

    def paired(self, cases, metric):
        array = np.asarray(cases)
        return ((array[:, :, 0] == self.truth) if metric == "successes" else
                (array[:, :, 1] == 65535)).all(axis=1).astype(np.int8)
