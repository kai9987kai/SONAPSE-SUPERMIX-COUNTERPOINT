"""Fresh, paired layouts for pending edits. Only words cross the model boundary."""
from collections import Counter
from hashlib import sha256
from random import Random

from .domain import (ARM, CANCEL, SWAP, FLIP_A, IDLE, QUERY_A, QUERY_B,
                     QUERY_XOR, RESET, UNKNOWN, trace)

FAMILIAR = ("id", "unknown")
SHIFTS = ("chain", "interrupt", "transfer")
DELAYS = (8, 16, 32, 64)
EDITS = (SWAP, FLIP_A)
QUERIES = (QUERY_A, QUERY_B, QUERY_XOR)


def _cells(split, n):
    if type(n) is not int or n < 32 or n % 32:
        raise ValueError("groups per cell must be a positive multiple of 32")
    if split not in ("development", "validation", "locked"):
        raise ValueError("unregistered split")
    return FAMILIAR + (SHIFTS if split == "locked" else ())


def _script(rng, cell, last, mode, wanted):
    """One token is a tuple. It supplies the two different counterfactual cues."""
    a, b = rng.randrange(2), rng.randrange(2)
    first = FLIP_A if last == SWAP else SWAP
    guard = (ARM, CANCEL)
    # Reads that discriminate an applied edit from a skipped one. A swap
    # requires unequal operands and cannot be detected by parity alone.
    edit_query = rng.choice((QUERY_A, QUERY_B if last == SWAP else QUERY_XOR))
    if cell == "id":
        if mode < 2:
            writes = [a, 2 + (1-a if last == SWAP else b)]
            return ([guard] + writes if mode == 0 else writes + [guard]) + [last], edit_query
        slot = rng.randrange(2)
        other = (1-slot)*2 + b
        moved = slot ^ int(mode == 2 and last == SWAP)
        return [other, ARM if mode == 2 else CANCEL, (2*slot, 2*slot+1), last], (
            rng.choice((QUERY_A + moved, QUERY_XOR)))
    if cell == "unknown":
        # Omitting one write by replacing it with IDLE preserves length.
        slot, enabled = mode // 2, mode % 2
        moved = slot ^ int(enabled and last == SWAP)
        q = rng.choice((QUERY_A + moved, QUERY_XOR))
        bit = wanted ^ (b if q == QUERY_XOR else 0)
        if enabled and last == FLIP_A and (slot == 0 or q == QUERY_XOR):
            bit ^= 1
        return [(1-slot)*2+b, ARM if enabled else CANCEL, (2*slot+bit, IDLE), last], q
    if cell == "chain":
        if mode == 0:
            # The first guard is decisive. SWAP moves the flipped bit into B.
            return [a, 2+(1-a), guard, first, ARM, last], (
                QUERY_B if last == SWAP else QUERY_A)
        if mode == 1:
            # A preliminary FLIP_A makes equal values unequal for the final swap.
            return [a, 2+(a if last == SWAP else b), ARM, first, guard, last], edit_query
        slot = rng.randrange(2)
        return [(1-slot)*2+b, (2*slot, 2*slot+1), ARM, first, ARM, last], (
            QUERY_A + (1-slot) if mode == 2 else QUERY_XOR)
    if cell == "interrupt":
        stale = [a, 2+b, ARM, first, ARM]
        if mode < 2:
            # The interruption occurs before or after a destructive write.
            write = 1-b if last == SWAP else 2+(1-a)
            middle = [guard, write] if mode == 0 else [write, guard]
            return stale + middle + [last], edit_query
        fresh = rng.randrange(2)
        # RESET must clear both stale values and the pending edit.
        return stale + [RESET, (0, 1), 2+fresh, last], (
            QUERY_A if mode == 2 else QUERY_XOR)
    # Transfer uses exactly one swap, then probes the carried bit or parity.
    # B is overwritten between the two active edits.
    initial = [a, (2, 3)] if first == SWAP else [(0, 1), 2+b]
    middle = [ARM, 2+(1-b)] if mode < 2 else [2+(1-b), ARM]
    carried = QUERY_B if last == SWAP else QUERY_A
    return initial + [ARM, first] + middle + [last], carried if mode % 2 == 0 else QUERY_XOR


def _draw(split, key, cell, index):
    rng = Random(f"pending/v2/{split}/{key}/{cell}/{index}")
    delay = DELAYS[index % 4]
    last = EDITS[index // 4 % 2]
    mode = index // 8 % 4
    # Orthogonal contrasts within each block of 32 layouts. Randomize the sign
    # by block so the first member's answer is not ordered by category.
    block = Random(f"orientation/{split}/{key}/{cell}/{index//32}")
    direction = (index % 32).bit_count() % 2 ^ block.randrange(2)
    wanted = (index & 1) ^ (mode & 1) ^ (last & 1) ^ block.randrange(2)
    script, q = _script(rng, cell, last, mode, wanted)
    # Shared, independently drawn read-only contexts. Include an unset read
    # before any write and inspect both slots after the first of two edits.
    schedule = [rng.choice(QUERIES)]
    cues = [rng.choices((IDLE, *QUERIES), k=8) for _ in range(3)]
    for pos, event in enumerate(script):
        if pos == len(script)-1:
            schedule.extend(cues[2])
        schedule.append(event)
        if pos in (0, 2):
            schedule.extend(cues[pos//2])
        if event in EDITS and pos != len(script)-1:
            schedule.extend([QUERY_A, QUERY_B])
        if event == RESET:
            schedule.extend([QUERY_A, QUERY_B])
    schedule.extend([IDLE]*delay + [q])
    words = [[x[i] if isinstance(x, tuple) else x for x in schedule] for i in (0, 1)]
    if cell == "unknown":
        if direction:
            words.reverse()
    elif trace(words[0])[-1] != 1 + direction:
        words.reverse()
    return {"cell": cell, "index": index, "words": words, "delay": delay}


def generate(split, key, n):
    return [_draw(split, key, cell, i) for cell in _cells(split, n) for i in range(n)]


def _structure(word):
    """Read the edit grammar from the actual input, without using cell labels."""
    ops = [x for x in word if x < IDLE or x == RESET]
    edits = [i for i, x in enumerate(ops) if x in EDITS]
    if not edits or edits[-1] != len(ops)-1:
        raise ValueError("missing final edit")
    if len(edits) == 1 and RESET not in ops and len(ops) in (3, 4):
        writes = [x//2 for x in ops if x < ARM]
        if (sum(x in (ARM, CANCEL) for x in ops) != 1 or
                len(set(writes)) != len(writes)):
            raise ValueError("invalid single-edit context")
        return "single", ops[-1], ops[-1]
    if (len(edits) != 2 or edits[0] != 3 or ops[3] == ops[-1] or
            ops[2] not in (ARM, CANCEL) or {x//2 for x in ops[:2]} != {0, 1}):
        raise ValueError("bad composition")
    first = ops[3]
    mid = ops[4:-1]
    if len(mid) == 1 and mid[0] in (ARM, CANCEL):
        return "chain", first, ops[-1]
    if ops[2] != ARM:
        raise ValueError("first edit must be active")
    if mid in ([ARM, 2], [ARM, 3], [2, ARM], [3, ARM]):
        return "transfer", first, ops[-1]
    if (len(mid) == 3 and mid[0] == ARM and min(mid[1:]) < ARM
            and max(mid[1:]) in (ARM, CANCEL)):
        return "interrupt", first, ops[-1]
    if len(mid) == 4 and mid[:2] == [ARM, RESET] and mid[2] < 2 and mid[3] in (2, 3):
        return "interrupt", first, ops[-1]
    raise ValueError("unregistered guarded sequence")


def audit(groups, split, n):
    cells = _cells(split, n)
    if len(groups) != len(cells)*n:
        raise ValueError("wrong number of groups")
    balance, seen, digest = {}, set(), sha256()
    for pos, group in enumerate(groups):
        cell, i = cells[pos//n], pos % n
        if set(group) != {"cell", "index", "delay", "words"} or (group["cell"], group["index"]) != (cell, i):
            raise ValueError("wrong cell or group order")
        delay = group["delay"]
        if delay not in DELAYS or len(group["words"]) != 2:
            raise ValueError("bad delay or pair count")
        x, y = group["words"]
        if (len(x) != len(y) or not 38 <= len(x) <= 103 or x[-1] not in QUERIES or
                x[-1-delay:] != [IDLE]*delay + [x[-1]] or x[-1-delay:] != y[-1-delay:] or
                sum(a != b for a, b in zip(x, y)) != 1):
            raise ValueError("non-matched histories")
        if len(x) != delay + {"id": 30, "unknown": 30, "chain": 34,
                             "transfer": 35, "interrupt": 39 if RESET in x else 36}[cell]:
            raise ValueError("unexpected layout size")
        labels = []
        for w in (x, y):
            actions = trace(w)
            if actions[0] != UNKNOWN:
                raise ValueError("missing initial unknown probe")
            labels.append(actions[-1])
            family, first, last = _structure(w)
            if family != ("single" if cell in FAMILIAR else cell):
                raise ValueError("composition contamination")
            raw = bytes(w)
            if raw in seen:
                raise ValueError("reused history")
            seen.add(raw)
            digest.update(bytes([len(w)]) + raw)
        if cell == "unknown":
            if labels.count(UNKNOWN) != 1 or min(labels) not in (1, 2):
                raise ValueError("bad unknown group")
        elif sorted(labels) != [1, 2]:
            raise ValueError("not opposite answers")
        counts = balance.setdefault(cell, {})
        for label, value in (("delay", delay), ("first_edit", first), ("last_edit", last),
                             ("query", x[-1]), ("first_answer", labels[0])):
            counts.setdefault(label, Counter())[str(value)] += 1
    for cell, counts in balance.items():
        if (counts["delay"] != {str(d): n//4 for d in DELAYS} or
                any(counts[k] != {str(e): n//2 for e in EDITS} for k in ("first_edit", "last_edit")) or
                counts["first_answer"] != ({"1": n//4, "2": n//4, "3": n//2} if cell == "unknown"
                                           else {"1": n//2, "2": n//2})):
            raise ValueError("unbalanced histories")
    return {"groups": len(groups), "episodes": len(seen), "ticks": sum(map(len, seen)),
            "sha256": digest.hexdigest(), "balance": balance}
