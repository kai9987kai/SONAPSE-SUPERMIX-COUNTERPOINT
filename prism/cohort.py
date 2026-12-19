"""V7 paired histories with dense edits and delayed readouts."""
from collections import Counter
from hashlib import sha256
from random import Random

from challenge.domain import (ARM, CANCEL, SWAP, FLIP_A, IDLE, QUERY_A, QUERY_B,
                              QUERY_XOR, RESET, UNKNOWN, trace)
from challenge.layouts import DELAYS, EDITS, QUERIES
from frontier.cohort import Batch
from horizon import cohort as previous
from pinpoint.cohort import _Script, _inspect

PRIMARY = ("handoff", "orbit", "occlusion", "residue")
CELLS = previous.CELLS + PRIMARY
_READS = (IDLE, *QUERIES)


def _handoff(p, slot, mode, k):
    # Each stage brackets a guarded edit with writes to the same *logical*
    # distractor. Its physical register changes whenever the carrier moves.
    w = p.events
    p.pick((0, 1))
    p.pick((2, 3))
    w.extend([ARM, (ARM, CANCEL), FLIP_A])
    p.pick(EDITS)
    p.probes()
    carrier = 0
    for j in range(k):
        w.append(ARM)
        bit = p.pick((2*(1-carrier), 2*(1-carrier)+1)) % 2
        if j % 3 == 0:
            op = EDITS[(slot+j) % 2]
            w.append(op)
        else:
            op = p.pick(EDITS)
        carrier ^= int(op == SWAP)
        p.pick(EDITS)
        # The parity sensor alternately samples before or after the overwrite.
        write = 2*(1-carrier) + (1-bit)
        w.extend([write, QUERY_XOR] if (mode+j) % 2 else [QUERY_XOR, write])
    return carrier


def _orbit(p, slot, mode, k):
    # SWAP consumes ARM, IDLE leaves it pending for FLIP_A. Equal initial
    # operands then differ in A, opposite initial operands differ in B.
    w = p.events
    a = p.pick((0, 1))
    w.extend([2+(a ^ slot), ARM, (SWAP, IDLE), QUERY_XOR, FLIP_A])
    p.pick(EDITS)
    p.probes()
    path = []
    for j in range(k):
        w.append(ARM)
        p.pick((ARM, IDLE, *QUERIES))
        if j < k//2:
            path.append(p.pick(EDITS))
        else:
            w.append(path.pop())
        p.pick(EDITS)
        # Unlike the active path, distractors and sensors need not retrace.
        if (mode+j) % 2:
            w.append(QUERY_XOR)
            p.pick((QUERY_A, QUERY_B))
        else:
            p.pick((QUERY_A, QUERY_B))
            w.append(QUERY_XOR)
    return slot


def _occlusion(p, slot, mode, k):
    # Exactly one register occupied in each history, on opposite sides.
    w = p.events
    w.extend([(2*slot, 2*(1-slot)), ARM, CANCEL])
    p.pick(EDITS)
    p.probes(parity=True)
    for j in range(k):
        w.append(ARM)
        p.pick((ARM, IDLE, *QUERIES))
        if j % 2:
            op = SWAP + FLIP_A - first
            w.append(op)
        else:
            first = op = p.pick(EDITS)
        slot ^= int(op == SWAP)
        p.pick(EDITS)
        w.extend([QUERY_XOR, QUERY_A + (mode+j) % 2])
    p.pick((2*(1-slot), 2*(1-slot)+1))
    p.pick(QUERIES)
    return slot


def _residue(p, slot, mode, k):
    # Cancel pending edits with resets. An edit before the next ARM is spent.
    w = p.events
    for j in range(k//2):
        w.extend([ARM, RESET])
        p.pick(EDITS)
        p.pick(range(4))
        w.append(ARM)
        p.pick(EDITS)
        p.pick(EDITS)
        p.pick(QUERIES)
    # Both values are overwritten after the cue. Only the pending flag
    # survives in one member, and is visible after the shared flip.
    w.extend([ARM, (ARM, RESET)])
    for x in (slot, 1-slot):
        p.pick((2*x, 2*x+1))
    w.extend([QUERY_XOR, FLIP_A])
    p.pick(EDITS)
    p.probes()
    carrier = 0
    for j in range(k//2):
        w.append(ARM)
        carrier ^= int(p.pick(EDITS) == SWAP)
        p.pick(EDITS)
        w.append(QUERY_XOR if (j+mode) % 2 else QUERY_A+carrier)
    return carrier


_SCRIPTS = dict(handoff=_handoff, orbit=_orbit, occlusion=_occlusion, residue=_residue)


def _pair(cell, i, rng=None, observed=None):
    delay, slot, mode = DELAYS[i % 4], i // 4 % 2, i // 8 % 2
    # Even count of six-tick stages. Residue spends eight ticks on each
    # pre-cue stage and four on each post-cue stage.
    fixed = 9 if cell == "handoff" else 10
    low = max(120, fixed + 48 + delay + 1)
    length = rng.randint(low, 127) if observed is None else len(observed)
    if not low <= length <= 127:
        raise ValueError("invalid length")
    blocks, extra = divmod(length - fixed - delay - 1, 12)
    p = _Script(rng, observed)
    p.pick(QUERIES)
    for _ in range(extra):
        p.pick(_READS)
    carrier = _SCRIPTS[cell](p, slot, mode, 2*blocks)
    p.events.extend([IDLE]*delay + [QUERY_XOR if i//16 % 2 else QUERY_A+carrier])
    if len(p.events) != length:
        raise ValueError("mis-sized script")
    cue, = [j for j,event in enumerate(p.events) if isinstance(event, tuple)]
    x, y = p.events.copy(), p.events.copy()
    x[cue], y[cue] = p.events[cue]
    if cell == "occlusion":
        # Flip the supplied value on both sides if needed for known-answer balance.
        if trace(x)[-1] != 1 + ((i % 2) ^ mode):
            x[cue] ^= 1
            y[cue] ^= 1
    return [x, y], 2*blocks, cue


def _draw(key, cell, i):
    rng = Random(f"pending/v7/locked/{key}/{cell}/{i}")
    words, _, _ = _pair(cell, i, rng=rng)
    block = Random(f"orientation/v7/locked/{key}/{cell}/{i//32}")
    direction = (i % 32).bit_count() % 2 ^ block.randrange(2)
    reverse = bool(direction) if cell == "occlusion" else trace(words[0])[-1] != 1 + direction
    if reverse:
        words.reverse()
    return dict(cell=cell, index=i, words=words, delay=DELAYS[i % 4])


def generate(split, key, n):
    groups = previous.generate(split, f"v7/{key}", n)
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
    labels = [trace(w)[-1] for w in (x,y)]
    if cell == "occlusion":
        if labels.count(UNKNOWN) != 1 or min(labels) not in (1, 2):
            raise ValueError("invalid missing-value pair")
    elif sorted(labels) != [1, 2]:
        raise ValueError("expected opposite answers")
    for w in (x,y):
        active, spent, adjacent = _inspect(w)
        if min(active, spent, adjacent) < 8:
            raise ValueError("insufficient active and spent edits")
        for name, value in (("active_edits", active), ("inactive_edits", spent),
                            ("adjacent_edits", adjacent)):
            counts.setdefault(name, Counter())[str(value)] += 1
    for name,value in (("length",len(x)), ("stages",stages), ("cue_index",cue),
                       ("delay",g["delay"]), ("query",x[-1]), ("first_answer",labels[0])):
        counts.setdefault(name, Counter())[str(value)] += 1
    direction = int(labels[0] == UNKNOWN) if cell == "occlusion" else labels[0]-1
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
        expected = ({"1": n//4, "2": n//4, "3": n//2} if cell == "occlusion"
                    else {"1": n//2, "2": n//2})
        if balance[cell]["first_answer"] != expected:
            raise ValueError("unbalanced orientation")
    return dict(groups=len(groups), episodes=len(seen), ticks=sum(map(len, seen)),
                counts={c:n for c in balance}, sha256=digest.hexdigest(), balance=balance)
