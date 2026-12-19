"""V5 paired pending-edit histories, independent of the acquisition methods."""
from collections import Counter
from hashlib import sha256
from random import Random

from challenge.domain import (ARM, CANCEL, SWAP, FLIP_A, IDLE, QUERY_A, QUERY_B,
                              QUERY_XOR, RESET, UNKNOWN, trace)
from challenge.layouts import DELAYS, EDITS, QUERIES
from focus import cohort as previous
from frontier.cohort import Batch

PRIMARY = ("braid", "burst", "latch", "partial")
CELLS = previous.CELLS + PRIMARY
# Prefix length, stage length, minimum stage count. Each word also has a
# variable read context and a fixed delay followed by one terminal question.
_SIZES = {"braid": (11, 24, 2), "burst": (6, 8, 7),
          "latch": (14, 8, 6), "partial": (15, 7, 6)}
_READS = (IDLE, *QUERIES)


class _Script:
    """Draw a grammar production, or parse its variable positions during audit."""
    def __init__(self, rng=None, observed=None):
        self.rng, self.observed = rng, observed
        self.events = []

    def pick(self, choices):
        x = (self.rng.choice(choices) if self.observed is None
             else self.observed[len(self.events)])
        if x not in choices:
            raise ValueError("unexpected grammar choice")
        self.events.append(x)
        return x

    def probes(self, parity=False):
        choices = list(QUERIES if parity else (QUERY_A, QUERY_B))
        while len(choices) > 1:
            choices.remove(self.pick(choices))
        self.events.extend(choices)


def _braid(p, slot, mode, k, extra):
    w = p.events
    w.append(ARM)
    v = p.pick((2*slot, 2*slot+1)) % 2
    w.extend([QUERY_A + 1-slot, 2*(1-slot)+(v ^ mode)])
    p.pick(_READS)
    p.pick(_READS)
    # A swap and a flip disagree only in A on equal inputs, only in B otherwise.
    w.extend([(SWAP, FLIP_A), SWAP])
    p.probes()
    carried = mode
    for _ in range(extra):
        p.pick(_READS)
    for j in range(k):
        # Both S F S F and F S F S complement both bits. Their intermediate
        # readouts expose order mistakes despite agreement at block boundaries.
        if (j + slot) % 2:
            w.append(ARM)
        p.pick((2*(1-carried), 2*(1-carried)+1))
        if not (j + slot) % 2:
            w.append(ARM)
        p.pick(_READS)
        first = None
        for t in range(4):
            if t:
                w.append(ARM)
            p.pick(_READS)
            if t == 0:
                first = p.pick(EDITS)
            else:
                w.append(first if t == 2 else SWAP + FLIP_A - first)
            if t in (0, 2):
                p.pick(EDITS)  # adjacent and unarmed
            p.probes()
    return carried


def _burst(p, slot, mode, k, extra):
    w = p.events
    w.extend([(2*slot, 2*slot+1), QUERY_A + 1-slot])
    p.pick((2*(1-slot), 2*(1-slot)+1))
    p.probes()
    for _ in range(extra):
        p.pick(_READS)
    for j in range(k):
        w.append(ARM)
        phase = (j + mode) % 6
        if phase == 2:
            w.append(CANCEL)
        elif phase in (1, 4):
            p.pick((2*(1-slot), 2*(1-slot)+1))
        elif phase == 3:
            w.append(ARM)
        else:
            p.pick(_READS)
        op = p.pick(EDITS)
        w.append(op)
        p.pick(EDITS)  # three uninterrupted attempts, at most one takes effect
        p.pick(_READS)
        p.probes()
        if phase != 2 and op == SWAP:
            slot ^= 1
    return slot


def _latch(p, slot, mode, k, extra):
    w = p.events
    w.extend([ARM, (CANCEL, IDLE)])
    a = p.pick((0, 1))
    w.extend([QUERY_XOR, 2+(1-a)])
    p.pick(_READS)
    p.probes()
    op = EDITS[slot]
    w.extend([op, op])
    p.probes()
    p.pick((2, 3))  # the single contrast survives in A
    slot = 0
    for _ in range(extra):
        p.pick(_READS)
    for j in range(k):
        w.append(ARM)
        x = p.pick((2*(1-slot), 2*(1-slot)+1))
        phase = (j + mode) % 6
        if phase == 1:
            w.append(CANCEL)
        elif phase == 4:
            w.append(ARM)
        else:
            p.pick(_READS)
        w.append(x ^ 1)  # overwrite the same slot before the pending edit
        op = p.pick(EDITS)
        p.pick(EDITS)
        p.probes()
        if phase != 1 and op == SWAP:
            slot ^= 1
    return slot


def _partial(p, slot, mode, k, extra):
    w = p.events
    p.pick((2, 3))
    p.probes()
    # Even a flip on an empty A consumes ARM. A spent swap must leave B alone.
    w.extend([ARM, FLIP_A, SWAP])
    p.probes()
    w.extend([ARM, RESET, QUERY_XOR, (2*slot, IDLE)])
    p.probes()
    for _ in range(extra):
        p.pick(_READS)
    for j in range(k):
        w.append(ARM)
        if j >= k//2 and (j-k//2) % 2 == 0:
            p.pick((2*(1-slot), 2*(1-slot)+1))
        elif j == 1 + mode:
            w.append(CANCEL)
        else:
            p.pick(_READS)
        active = w[-1] != CANCEL
        op = p.pick(EDITS)
        p.pick(EDITS)
        p.probes(parity=True)
        if active and op == SWAP:
            slot ^= 1
    return slot


_FAMILY = dict(braid=_braid, burst=_burst, latch=_latch, partial=_partial)


def _pair(cell, i, rng=None, observed=None):
    delay, slot, mode = DELAYS[i % 4], i // 4 % 2, i // 8 % 2
    start, width, minimum = _SIZES[cell]
    low = max(110, start + width*minimum + delay + 1)
    length = rng.randint(low, 127) if observed is None else len(observed)
    if not low <= length <= 127:
        raise ValueError("wrong history length")
    k, extra = divmod(length - start - delay - 1, width)
    p = _Script(rng, observed)
    p.pick(QUERIES)
    final = _FAMILY[cell](p, slot, mode, k, extra)
    p.events.extend([IDLE] * delay + [QUERY_XOR if i // 16 % 2 else QUERY_A + final])
    if len(p.events) != length:
        raise ValueError("bad grammar length")
    pos = next(j for j,x in enumerate(p.events) if isinstance(x, tuple))
    x, y = p.events.copy(), p.events.copy()
    x[pos], y[pos] = p.events[pos]
    if cell == "partial":
        # Balance the known half independently of which twin goes first.
        wanted = 1 + ((i % 2) ^ (i // 8 % 2))
        if trace(x)[-1] != wanted:
            x[pos] ^= 1
    return [x, y], k


def _draw(key, cell, i):
    rng = Random(f"pending/v5/locked/{key}/{cell}/{i}")
    words, _ = _pair(cell, i, rng=rng)
    block = Random(f"orientation/v5/locked/{key}/{cell}/{i // 32}")
    direction = (i % 32).bit_count() % 2 ^ block.randrange(2)
    reverse = bool(direction) if cell == "partial" else trace(words[0])[-1] != 1 + direction
    if reverse:
        words.reverse()
    return dict(cell=cell, index=i, words=words, delay=DELAYS[i % 4])


def generate(split, key, n):
    groups = previous.generate(split, f"v5/{key}", n)
    if split == "locked":
        groups.extend(_draw(key, c, i) for c in PRIMARY for i in range(n))
    return groups


def _inspect(w):
    """Count actual active and spent edits directly from the input stream."""
    armed = False
    active = spent = adjacent = 0
    for i, event in enumerate(w):
        if event in (ARM, CANCEL, RESET):
            armed = event == ARM
        elif event in EDITS:
            active += armed
            spent += not armed
            adjacent += int(i > 0 and w[i-1] in EDITS)
            armed = False
    return active, spent, adjacent


def _audit_pair(g, cell, i, counts):
    if (set(g) != {"cell", "index", "words", "delay"} or g["cell"] != cell or
            type(g["index"]) is not int or g["index"] != i or
            type(g["delay"]) is not int or g["delay"] != DELAYS[i % 4] or
            len(g["words"]) != 2):
        raise ValueError("invalid pair or metadata")
    x, y = g["words"]
    if (len(x) != len(y) or any(type(v) is not int or not 0 <= v <= RESET
                               for w in (x,y) for v in w)):
        raise ValueError("invalid history")
    expected, stages = _pair(cell, i, observed=x)
    if [x,y] != expected and [y,x] != expected:
        raise ValueError("wrong script or counterfactual cue")
    labels = [trace(w)[-1] for w in (x,y)]
    if cell == "partial":
        if labels.count(UNKNOWN) != 1 or min(labels) not in (1, 2):
            raise ValueError("missing or invalid answer")
    elif sorted(labels) != [1, 2]:
        raise ValueError("expected opposite answers")
    for w in (x,y):
        active, spent, adjacent = _inspect(w)
        if active < 5 or spent < 5 or adjacent < 5:
            raise ValueError("insufficient active and spent edits")
        for name, value in (("active_edits", active), ("inactive_edits", spent),
                            ("adjacent_edits", adjacent)):
            counts.setdefault(name, Counter())[str(value)] += 1
    for name, value in (("length", len(x)), ("stages", stages), ("delay", g["delay"]),
                        ("query", x[-1]), ("first_answer", labels[0])):
        counts.setdefault(name, Counter())[str(value)] += 1


def audit(groups, split, n):
    if type(n) is not int or n < 32 or n % 32:
        raise ValueError("groups per cell must be a positive multiple of 32")
    if split != "locked":
        return previous.audit(groups, split, n)
    if len(groups) != n * len(CELLS):
        raise ValueError("wrong group count")
    cut = n * len(previous.CELLS)
    balance = previous.audit(groups[:cut], split, n)["balance"]
    seen, digest = set(), sha256()
    for pos,g in enumerate(groups):
        if pos >= cut:
            cell = CELLS[pos // n]
            _audit_pair(g, cell, pos % n, balance.setdefault(cell, {}))
        for word in g["words"]:
            raw = bytes(word)
            if raw in seen:
                raise ValueError("duplicate history")
            seen.add(raw)
            digest.update(bytes([len(raw)]) + raw)
    for cell in PRIMARY:
        expected = ({"1": n//4, "2": n//4, "3": n//2} if cell == "partial"
                    else {"1": n//2, "2": n//2})
        if balance[cell]["first_answer"] != expected:
            raise ValueError("unbalanced orientation")
    return dict(groups=len(groups), episodes=len(seen), ticks=sum(map(len, seen)),
                counts={c:n for c in balance}, sha256=digest.hexdigest(), balance=balance)
