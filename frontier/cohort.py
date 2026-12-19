"""Fresh pending-edit cohorts and exact four-tick scoring. No learner access."""
from collections import Counter
from hashlib import sha256
from random import Random

import numpy as np

from challenge import layouts
from challenge.domain import ARM, CANCEL, IDLE, QUERY_A, QUERY_B, QUERY_XOR, RESET, SWAP, trace
from challenge.layouts import DELAYS, EDITS, QUERIES
from challenge.measure import METRICS

CELLS = layouts.FAMILIAR + layouts.SHIFTS + ("cascade",)
_READS = (IDLE, *QUERIES)


def _cascade(key, i):
    rng = Random(f"pending/v3/locked/{key}/cascade/{i}")
    delay, last, mode = DELAYS[i % 4], EDITS[i // 4 % 2], i // 8 % 4
    other = EDITS[1 - i // 4 % 2]
    # The varied bit changes slots only when there is exactly one active swap.
    slot = mode // 2
    moved = slot ^ int(other == SWAP)
    query = QUERY_XOR if mode % 2 else QUERY_A + moved
    support = 2 * (1 - slot) + rng.randrange(2)
    noise = [rng.choices(_READS, k=6) for _ in range(5)]
    probe = [QUERY_A, QUERY_B]
    # Three active edits. The second edit tests consumption of the first ARM,
    # the third tests an explicit cancellation across a delay.
    common = [rng.choice(QUERIES), ARM, 2 * slot, *noise[0], support,
              last, *probe, *noise[1], other, *probe, ARM, *noise[2],
              CANCEL, last, *probe, *noise[3], ARM, other, *probe,
              ARM, *noise[4], last] + [IDLE] * delay + [query]
    twin = common.copy()
    twin[2] += 1
    words = [common, twin]
    block = Random(f"orientation/v3/locked/{key}/cascade/{i // 32}")
    direction = (i % 32).bit_count() % 2 ^ block.randrange(2)
    if trace(common)[-1] != 1 + direction:
        words.reverse()
    return dict(cell="cascade", index=i, words=words, delay=delay)


def generate(split, key, n):
    groups = layouts.generate(split, f"v3/{key}", n)
    if split == "locked":
        groups.extend(_cascade(key, i) for i in range(n))
    return groups


def _check_context(word, cell, i, delay):
    """Validate the positions of read contexts and forced probes in each family."""
    last = EDITS[i // 4 % 2]
    if (word[0] not in QUERIES or word[-2-delay] != last or
            word[-1-delay:-1] != [IDLE] * delay):
        raise ValueError("wrong initial probe, final edit or delay")
    if cell == "cascade":
        mode = i // 8 % 4
        slot, other = mode // 2, EDITS[1 - i // 4 % 2]
        q = QUERY_XOR if mode % 2 else QUERY_A + (slot ^ int(other == SWAP))
        core = word[:3] + word[9:13] + word[19:23] + word[29:33] + word[39:44] + word[50:51]
        if (word[2] // 2 != slot or word[9] // 2 != 1 - slot or word[-1] != q or
                core != [word[0], ARM, word[2], word[9], last, QUERY_A, QUERY_B,
                         other, QUERY_A, QUERY_B, ARM, CANCEL, last, QUERY_A, QUERY_B,
                         ARM, other, QUERY_A, QUERY_B, ARM, last]):
            raise ValueError("wrong cascade script")
        windows = [word[j:j+6] for j in (3, 13, 23, 33, 44)]
    else:
        windows = [word[2:10], word[12:20], word[-delay-10:-delay-2]]
        if cell in layouts.SHIFTS and word[21:23] != [QUERY_A, QUERY_B]:
            raise ValueError("missing post-edit probes")
        if RESET in word and word[25:27] != [QUERY_A, QUERY_B]:
            raise ValueError("missing post-reset probes")
    if any(x not in _READS for window in windows for x in window):
        raise ValueError("non-read in context")


def audit(groups, split, n):
    # The original audit checks known families, including matched cues, answers,
    # structure, balance and ordering. Check the stronger context rules below.
    if type(n) is not int or n < 32 or n % 32:
        raise ValueError("groups per cell must be a positive multiple of 32")
    count = (len(CELLS) - 1) * n if split == "locked" else len(groups)
    result = layouts.audit(groups[:count], split, n)
    if split == "locked" and len(groups) != len(CELLS) * n:
        raise ValueError("wrong number of groups")
    digest, seen = sha256(), set()
    balance = result["balance"]
    for pos, group in enumerate(groups):
        i = pos % n
        cell = CELLS[pos // n]
        if (set(group) != {"cell", "index", "delay", "words"} or
                (group["cell"], group["index"]) != (cell, i) or
                type(group["index"]) is not int or type(group["delay"]) is not int or
                group["delay"] != DELAYS[i % 4] or len(group["words"]) != 2):
            raise ValueError("wrong group metadata")
        delay = group["delay"]
        x, y = group["words"]
        if cell == "cascade":
            if (len(x) != 52 + delay or len(y) != len(x) or x[:2] != y[:2] or
                    x[3:] != y[3:] or x[2] == y[2]):
                raise ValueError("unmatched cascade histories")
            labels = [trace(w)[-1] for w in (x, y)]
            if sorted(labels) != [1, 2]:
                raise ValueError("expected opposite answers")
            counts = balance.setdefault(cell, {})
            for k, v in (("delay", delay), ("first_edit", x[10]), ("last_edit", x[50]),
                         ("query", x[-1]), ("first_answer", labels[0])):
                counts.setdefault(k, Counter())[str(v)] += 1
        for w in (x, y):
            _check_context(w, cell, i, delay)
            raw = bytes(w)
            if raw in seen:
                raise ValueError("reused history")
            seen.add(raw)
            digest.update(bytes([len(raw)]) + raw)
    if split == "locked" and balance["cascade"]["first_answer"] != {"1": n//2, "2": n//2}:
        raise ValueError("unbalanced cascade answers")
    return dict(groups=len(groups), episodes=len(seen), ticks=sum(map(len, seen)),
                counts={c: n for c in balance}, sha256=digest.hexdigest(), balance=balance)


# Four two-bit action differences in chronological order, low bits first.
_MISMATCH = ((np.arange(256)[:, None] >> np.arange(0, 8, 2)) & 3) != 0
_ERRORS = _MISMATCH.sum(axis=1).astype(np.uint8)
_FIRST = _MISMATCH.argmax(axis=1).astype(np.int8)
_FIRST[0] = -1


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
        if lengths.min() < 1 or lengths.max() > 127:
            raise ValueError("expected 1 to 127 ticks per history")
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
        return scores, np.stack((answers, first), axis=2).astype(np.int8)

    def paired(self, cases, metric):
        array = np.asarray(cases)
        return ((array[:, :, 0] == self.truth) if metric == "successes" else
                (array[:, :, 1] == -1)).all(axis=1).astype(np.int8)
