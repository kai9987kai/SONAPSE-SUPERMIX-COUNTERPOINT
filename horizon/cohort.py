"""Long paired histories for the V6 pending-edit experiment."""
from collections import Counter
from hashlib import sha256
from random import Random

from challenge.domain import (ARM, CANCEL, SWAP, FLIP_A, IDLE, QUERY_A,
                              QUERY_XOR, RESET, UNKNOWN, trace)
from challenge.layouts import DELAYS, EDITS, QUERIES
from frontier.cohort import Batch
from pinpoint import cohort as previous

PRIMARY = ("mirror", "vacancy", "echo", "splice")
CELLS = previous.CELLS + PRIMARY
_READS = (IDLE, *QUERIES)


def _attempt(p, cancel_first, repeat=None):
    """Eight ticks. Optional interruption followed by a fresh ARM."""
    if cancel_first:
        p.events.extend([ARM, CANCEL])
        p.pick(EDITS)
        p.events.append(ARM)
    else:
        p.events.extend([ARM, IDLE])
    if repeat is None:
        repeat = p.pick(EDITS)
    else:
        p.events.append(repeat)
    p.pick(EDITS)
    p.probes(parity=not cancel_first)
    if not cancel_first:
        p.pick(_READS)
    return repeat


def _mirror(p, slot, mode, k):
    # SWAP on unequal operands versus cancellation complements *both* bits.
    # Both branches consume ARM. No intervening write can destroy the symmetry.
    v = p.pick((2*slot, 2*slot+1)) % 2
    p.events.append(ARM)
    p.pick(QUERIES)
    p.events.extend([2*(1-slot) + (v ^ 1), (SWAP, CANCEL)])
    p.pick(EDITS)
    p.probes(parity=True)
    for j in range(k):
        _attempt(p, (mode+j) % 2)
    return slot


def _vacancy(p, slot, mode, k):
    # Only the first branch retains a value. Both start the chain unarmed.
    p.events.extend([2*slot, ARM])
    p.pick(QUERIES)
    p.events.extend([ARM, (CANCEL, RESET)])
    p.pick(EDITS)
    p.probes(parity=True)
    for j in range(k):
        p.events.append(ARM)
        if (mode+j) % 2:
            p.events.append(IDLE)
        else:
            p.pick((ARM, *QUERIES))
        if j % 2 == 0:
            first = op = p.pick(EDITS)
        else:
            op = SWAP + FLIP_A - first
            p.events.append(op)
        p.events.append(SWAP + FLIP_A - op)
        p.pick(EDITS)
        p.probes(parity=True)
        slot ^= int(op == SWAP)
    return slot


def _echo(p, slot, mode, k):
    # A pending bit distinguishes two histories before any visible divergence.
    a = p.pick((0, 1))
    p.events.extend([2+(1-a), ARM, CANCEL, (ARM, IDLE)])
    p.pick(QUERIES)
    p.pick(QUERIES)
    p.events.append(EDITS[slot])
    p.pick(EDITS)
    p.probes()
    p.pick((2, 3))
    p.events.append(QUERY_XOR)
    # Each edit is its own inverse. A skip-both mistake can pass the terminal
    # question, but the probe between the two executions still tests it.
    for j in range(0, k, 2):
        interrupted = (mode+j//2) % 2
        op = _attempt(p, interrupted)
        _attempt(p, not interrupted, op)
    return 0


def _splice(p, slot, mode, k):
    # Short stale episodes end with a reset while a command is pending.
    w = p.events
    w.extend([ARM, CANCEL])
    for _ in range(k//2):
        p.pick(range(4))
        w.append(ARM)
        p.pick(EDITS)
        p.pick(EDITS)
        p.pick(QUERIES)
        w.extend([ARM, RESET, QUERY_XOR])
    w.extend([ARM, RESET])
    p.pick(EDITS)
    w.extend([QUERY_XOR, (2*slot, 2*slot+1)])
    p.pick((2*(1-slot), 2*(1-slot)+1))
    w.append(ARM)
    op = p.pick(EDITS)
    p.pick(EDITS)
    p.probes()
    slot ^= int(op == SWAP)
    for j in range(k-k//2):
        # Interrupt ARM with a read and a destructive write in either order.
        w.append(ARM)
        w.append(IDLE if (mode+j) % 2 else QUERY_XOR)
        p.pick((2*(1-slot), 2*(1-slot)+1))
        w.append(QUERY_XOR if (mode+j) % 2 else IDLE)
        op = p.pick(EDITS)
        p.pick(EDITS)
        p.probes()
        slot ^= int(op == SWAP)
    return slot


_SCRIPTS = dict(mirror=_mirror, vacancy=_vacancy, echo=_echo, splice=_splice)


def _pair(cell, i, rng=None, observed=None):
    delay, slot, mode = DELAYS[i % 4], i // 4 % 2, i // 8 % 2
    # Reserve fixed ticks, six eight-tick stages, a delay and a final read.
    reveal = cell in ("mirror", "vacancy")
    fixed = 12 if reveal else 14
    low = max(120, fixed + 48 + delay + 1)
    length = rng.randint(low, 127) if observed is None else len(observed)
    if not low <= length <= 127:
        raise ValueError("invalid length")
    k, extra = divmod(length - fixed - delay - 1, 8)
    if cell == "echo" and k % 2:
        k, extra = k-1, extra+8
    # The same script can parse an observed history by reading only free draws.
    p = previous._Script(rng, observed)
    p.pick(QUERIES)
    for _ in range(extra):
        p.pick(_READS)
    start = len(p.events)
    carrier = _SCRIPTS[cell](p, slot, mode, k)
    if reveal:
        p.pick((2*(1-carrier), 2*(1-carrier)+1))
        p.pick(QUERIES)
    p.events.extend([IDLE]*delay + [QUERY_XOR if i//16 % 2 else QUERY_A+carrier])
    if len(p.events) != length:
        raise ValueError("mis-sized script")
    cue, = [j for j,event in enumerate(p.events) if isinstance(event, tuple)]
    x, y = p.events.copy(), p.events.copy()
    x[cue], y[cue] = p.events[cue]
    if cell == "vacancy":
        # Balance the known answer independently of member order.
        if trace(x)[-1] != 1 + ((i % 2) ^ mode):
            x[start] ^= 1
            y[start] ^= 1
    return [x, y], k, cue


def _draw(key, cell, i):
    rng = Random(f"pending/v6/locked/{key}/{cell}/{i}")
    words, _, _ = _pair(cell, i, rng=rng)
    block = Random(f"orientation/v6/locked/{key}/{cell}/{i//32}")
    direction = (i % 32).bit_count() % 2 ^ block.randrange(2)
    reverse = bool(direction) if cell == "vacancy" else trace(words[0])[-1] != 1 + direction
    if reverse:
        words.reverse()
    return dict(cell=cell, index=i, words=words, delay=DELAYS[i % 4])


def generate(split, key, n):
    groups = previous.generate(split, f"v6/{key}", n)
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
    if cell == "vacancy":
        if labels.count(UNKNOWN) != 1 or min(labels) not in (1, 2):
            raise ValueError("invalid missing-value pair")
    elif sorted(labels) != [1, 2]:
        raise ValueError("expected opposite answers")
    for w in (x,y):
        active, spent, adjacent = previous._inspect(w)
        if min(active, spent, adjacent) < 6:
            raise ValueError("insufficient active and spent edits")
        for name, value in (("active_edits", active), ("inactive_edits", spent),
                            ("adjacent_edits", adjacent)):
            counts.setdefault(name, Counter())[str(value)] += 1
    for name,value in (("length",len(x)), ("stages",stages), ("cue_index",cue),
                       ("delay",g["delay"]), ("query",x[-1]), ("first_answer",labels[0])):
        counts.setdefault(name, Counter())[str(value)] += 1
    direction = int(labels[0] == UNKNOWN) if cell == "vacancy" else labels[0]-1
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
        expected = ({"1": n//4, "2": n//4, "3": n//2} if cell == "vacancy"
                    else {"1": n//2, "2": n//2})
        if balance[cell]["first_answer"] != expected:
            raise ValueError("unbalanced orientation")
    return dict(groups=len(groups), episodes=len(seen), ticks=sum(map(len, seen)),
                counts={c:n for c in balance}, sha256=digest.hexdigest(), balance=balance)
