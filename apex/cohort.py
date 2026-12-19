"""V8 pairs with the same complete action trace until the last query."""
from collections import Counter
from hashlib import sha256
from random import Random

from challenge.domain import (ARM, CANCEL, SWAP, FLIP_A, IDLE, QUERY_A,
                              QUERY_XOR, RESET, UNKNOWN, trace)
from challenge.layouts import DELAYS, EDITS, QUERIES
from frontier.cohort import Batch
from pinpoint.cohort import _Script, _inspect
from prism import cohort as previous

PRIMARY = ("crossing", "veto", "shadow", "detour")
CELLS = previous.CELLS + PRIMARY
_READS = (IDLE, *QUERIES)


def _crossing(p, slot, mode, k):
    # A swap of unequal bits complements both values. Guard cancellation
    # stops the pending IDLE branch from performing an extra edit.
    w = p.events
    a = p.pick((0, 1))
    w.extend([2+(1-a), ARM, (SWAP, IDLE), CANCEL])
    for j in range(k):
        for t in range(2):
            w.append(ARM)
            if t == (j+mode) % 2:
                p.pick((ARM, CANCEL, IDLE, QUERY_XOR))
                w.append(ARM)
            if t == 0:
                first = p.pick(EDITS)
            else:
                w.append(SWAP + FLIP_A - first)
            p.pick(EDITS)
            w.append(QUERY_XOR)
    # Parity stayed equal. Destroy only the other register's contrast.
    p.pick((2*(1-slot), 2*(1-slot)+1))
    w.append(QUERY_A+1-slot)
    return slot


def _veto(p, slot, mode, k):
    # Exercise cancellation on both sides of a read. Each block contains
    # two active edits and three inactive ones, including a cancelled one.
    w = p.events
    p.pick((0, 1))
    p.pick((2, 3))
    for j in range(k):
        for t in range(2):
            if t == (j+mode) % 2:
                w.extend([ARM, CANCEL])
                p.pick(EDITS)
            w.append(ARM)
            if t == 0:
                first = p.pick(EDITS)
            else:
                w.append(SWAP + FLIP_A - first)
            p.pick(EDITS)
            if t == 0:
                p.pick(QUERIES)
    # Both registers are rewritten after the cue. Only the flag can differ.
    w.extend([ARM, (CANCEL, IDLE)])
    p.pick((2*slot, 2*slot+1))
    w.append(QUERY_XOR)
    p.pick((2*(1-slot), 2*(1-slot)+1))
    p.pick(QUERIES)
    w.append(FLIP_A)
    p.pick(EDITS)
    return 0


def _shadow(p, slot, mode, k):
    # Only IDLE preserves the first value. Subsequent reads and writes
    # follow the other value, even as the occupied slots exchange places.
    w = p.events
    w.extend([2*slot, ARM, (IDLE, RESET), FLIP_A])
    p.pick(EDITS)
    p.pick((2*(1-slot), 2*(1-slot)+1))
    w.append(QUERY_A+1-slot)
    for j in range(k):
        for t in range(2):
            w.append(ARM)
            if t == (j+mode) % 2:
                p.pick((2*(1-slot), 2*(1-slot)+1))
            else:
                p.pick((ARM, IDLE, QUERY_A+1-slot))
            if t == 0:
                first = op = p.pick(EDITS)
            else:
                op = SWAP + FLIP_A - first
                w.append(op)
            slot ^= int(op == SWAP)
            p.pick(EDITS)
            w.append(QUERY_A+1-slot)
    return slot


def _detour(p, slot, mode, k):
    # Each consecutive pair on the way out executes one swap and one flip.
    w = p.events
    p.pick((0, 1))
    p.pick((2, 3))
    path = []
    for j in range(k):
        w.append(ARM)
        p.pick((ARM, *_READS))
        if j == 0:
            w.append(EDITS[slot])
        elif j % 2:
            w.append(SWAP + FLIP_A - path[-1])
        else:
            p.pick(EDITS)
        path.append(w[-1])
        p.pick(EDITS)
        p.pick(QUERIES)
    # Toggle just one copy of A at the turning point. The return trip
    # inverts the outward path. Only the unaffected bit is ever probed.
    w.extend([ARM, ARM, (CANCEL, IDLE)] if mode else [ARM, CANCEL, (ARM, IDLE)])
    w.append(FLIP_A)
    p.pick(EDITS)
    carrier = 0
    for op in reversed(path):
        w.append(ARM)
        p.pick((ARM, IDLE, QUERY_A+1-carrier))
        w.append(op)
        carrier ^= int(op == SWAP)
        p.pick(EDITS)
        w.append(QUERY_A+1-carrier)
    return carrier


_SCRIPTS = dict(crossing=_crossing, veto=_veto, shadow=_shadow, detour=_detour)


def _pair(cell, i, rng=None, observed=None):
    delay, slot, mode = DELAYS[i % 4], i // 4 % 2, i // 8 % 2
    fixed = 11 if cell == "veto" else 8
    low = max(120, fixed + 50 + delay + 1)
    length = rng.randint(low, 127) if observed is None else len(observed)
    if not low <= length <= 127:
        raise ValueError("invalid length")
    k, extra = divmod(length - fixed - delay - 1, 10)
    p = _Script(rng, observed)
    p.pick(QUERIES)
    for _ in range(extra):
        p.pick(_READS)
    carrier = _SCRIPTS[cell](p, slot, mode, k)
    p.events.extend([IDLE]*delay + [QUERY_XOR if i//16 % 2 else QUERY_A+carrier])
    if len(p.events) != length:
        raise ValueError("mis-sized script")
    cue, = [j for j,event in enumerate(p.events) if isinstance(event, tuple)]
    x, y = p.events.copy(), p.events.copy()
    x[cue], y[cue] = p.events[cue]
    if cell == "shadow":
        # Balance the known answer. The supplied bit precedes both the
        # cue and the first edit. RESET removes it in the other member.
        if trace(x)[-1] != 1 + ((i % 2) ^ mode):
            x[cue-2] ^= 1
            y[cue-2] ^= 1
    return [x, y], 2*k, cue


def _draw(key, cell, i):
    rng = Random(f"pending/v8/locked/{key}/{cell}/{i}")
    words, _, _ = _pair(cell, i, rng=rng)
    block = Random(f"orientation/v8/locked/{key}/{cell}/{i//32}")
    direction = (i % 32).bit_count() % 2 ^ block.randrange(2)
    reverse = bool(direction) if cell == "shadow" else trace(words[0])[-1] != 1 + direction
    if reverse:
        words.reverse()
    return dict(cell=cell, index=i, words=words, delay=DELAYS[i % 4])


def generate(split, key, n):
    groups = previous.generate(split, f"v8/{key}", n)
    if split == "locked":
        groups.extend(_draw(key, c, i) for c in PRIMARY for i in range(n))
    return groups


def _audit_pair(g, cell, i, counts):
    if (set(g) != {"cell","index","words","delay"} or g["cell"] != cell or
            type(g["index"]) is not int or g["index"] != i or
            type(g["delay"]) is not int or g["delay"] != DELAYS[i % 4] or
            len(g["words"]) != 2):
        raise ValueError("invalid pair metadata")
    x,y = g["words"]
    if (len(x) != len(y) or any(type(v) is not int or not 0 <= v <= RESET
                               for w in (x,y) for v in w)):
        raise ValueError("invalid history")
    expected, stages, cue = _pair(cell, i, observed=x)
    if [x,y] != expected and [y,x] != expected:
        raise ValueError("wrong script or counterfactual cue")
    a, b = trace(x), trace(y)
    if a[:-1] != b[:-1]:
        raise ValueError("premature distinguishing output")
    labels = (a[-1], b[-1])
    if cell == "shadow":
        if labels.count(UNKNOWN) != 1 or min(labels) not in (1, 2):
            raise ValueError("invalid missing-value pair")
    elif sorted(labels) != [1, 2]:
        raise ValueError("expected opposite answers")
    for w in (x,y):
        active, spent, adjacent = _inspect(w)
        if min(active, spent, adjacent) < 10:
            raise ValueError("insufficient active and spent edits")
        for name, value in (("active_edits", active), ("inactive_edits", spent),
                            ("adjacent_edits", adjacent)):
            counts.setdefault(name, Counter())[str(value)] += 1
    for name,value in (("length",len(x)), ("stages",stages), ("cue_index",cue),
                       ("delay",g["delay"]), ("query",x[-1]), ("first_answer",labels[0])):
        counts.setdefault(name, Counter())[str(value)] += 1
    direction = int(labels[0] == UNKNOWN) if cell == "shadow" else labels[0]-1
    return direction ^ ((i % 32).bit_count() % 2)


def audit(groups, split, n):
    if type(n) is not int or n < 32 or n % 32:
        raise ValueError("groups per cell must be a positive multiple of 32")
    if split != "locked":
        return previous.audit(groups, split, n)
    if len(groups) != n * len(CELLS):
        raise ValueError("wrong group count")
    cut = n * len(previous.CELLS)
    balance = previous.audit(groups[:cut], split, n)["balance"]
    digest, seen = sha256(), set()
    for pos,g in enumerate(groups):
        if pos >= cut:
            cell = CELLS[pos//n]
            sign = _audit_pair(g, cell, pos % n, balance.setdefault(cell, {}))
            if pos % 32 == 0:
                orientation = sign
            elif orientation != sign:
                raise ValueError("wrong block orientation")
        for word in g["words"]:
            raw = bytes(word)
            if raw in seen:
                raise ValueError("duplicate history")
            seen.add(raw)
            digest.update(bytes([len(raw)]) + raw)
    for cell in PRIMARY:
        expected = ({"1": n//4, "2": n//4, "3": n//2} if cell == "shadow"
                    else {"1": n//2, "2": n//2})
        if balance[cell]["first_answer"] != expected:
            raise ValueError("unbalanced orientation")
    return dict(groups=len(groups), episodes=len(seen), ticks=sum(map(len, seen)),
                counts={c:n for c in balance}, sha256=digest.hexdigest(), balance=balance)
