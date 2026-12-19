"""V4 six-edit contrasts. Only the event histories cross the model boundary."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from itertools import product
from random import Random

from challenge.domain import (ARM, CANCEL, SWAP, FLIP_A, IDLE, QUERY_A, QUERY_B,
                              QUERY_XOR, RESET, table, trace)
from challenge.layouts import DELAYS, EDITS, QUERIES
from frontier import cohort as previous
from frontier.cohort import Batch

PRIMARY = ("relay", "rearm", "recovery", "masked")
CELLS = previous.CELLS + PRIMARY
_ROWS = table()
_PARTIAL = (QUERY_A, QUERY_B, QUERY_XOR)
_READS = range(IDLE, QUERY_XOR + 1)
_GUARDS = ((ARM, CANCEL, ARM), (ARM,), (CANCEL, ARM),
           (ARM, ARM), (ARM,), (CANCEL, ARM))


@lru_cache(None)
def _design(cell, index):
    """Choose from all valid orderings of the four interior active operations."""
    first, last = EDITS[index // 4 % 2], EDITS[index // 8 % 2]
    slot = index // 16
    if cell == "masked" and first == FLIP_A:
        slot = 0
    choices = []
    for middle in product(EDITS, repeat=4):
        ops = (first, *middle, last)
        if not 2 <= ops.count(SWAP) <= 4:
            continue
        if cell == "recovery" and ops[0] == ops[1]:
            continue
        if cell == "masked":
            # With only one known bit, FLIP_A must act on an occupied A.
            at = slot
            for op in ops:
                if op == FLIP_A and at == 1:
                    break
                at ^= int(op == SWAP)
            else:
                choices.append(ops)
        else:
            choices.append(ops)
    return slot, tuple(choices)


def _pattern(cell, i, slot, ops, bit):
    """A tuple marks the single cue. A range allows a shared random event."""
    mode = i // 16 % 2
    p = [range(QUERY_A, QUERY_XOR + 1)]
    cue = (slot * 2, slot * 2 + 1)
    if cell == "rearm":
        # Both versions show the same readouts while the command is pending.
        # After the discriminating edit, overwrite B. The contrast persists in A.
        p += [bit, *_PARTIAL, ARM, (ARM, CANCEL), 2 + (1 - bit), QUERY_A, QUERY_B,
              ops[0], QUERY_A, QUERY_B, range(2, 4)]
        slot = 0
    elif cell == "recovery":
        # Only the stale bit is present for the first two active edits.
        p += [2 * int(ops[0] == SWAP) + bit, *_PARTIAL]
    else:
        p += [cue, *_PARTIAL]
    for j, op in enumerate(ops):
        if cell == "relay":
            write = 2 * (1 - slot) + bit
            p += [write, ARM] if (j + mode) % 2 else [ARM, write]
            # Complement the previous distractor even after a FLIP of that slot.
            bit ^= int(not (op == FLIP_A and slot == 1))
        elif cell == "rearm":
            p.extend(_GUARDS[(j + 3 * mode) % 6])
        elif cell == "recovery" and j == 2:
            # RESET must cancel ARM as well as erase the old value.
            other = 2 * (1 - slot)
            p += [ARM, RESET, *_PARTIAL, cue, SWAP, QUERY_A, QUERY_B,
                  ARM, range(other, other + 2)]
        else:
            if cell == "masked" and j in (1, 4):
                if j == (1 if mode else 4):
                    p += [ARM, CANCEL]
                p += [SWAP, *_PARTIAL]
            p.append(ARM)
        p += [_READS] * (4 if cell in ("relay", "recovery") else 3)
        p.append(op)
        if cell != "recovery" or j >= 2:
            slot ^= int(op == SWAP)
        if j < 5:
            p.extend(_PARTIAL if cell == "masked" else (QUERY_A, QUERY_B))
    # XOR is insensitive to a swap. A final flip needs a read involving A.
    parity = cell != "masked" and ops[-1] == FLIP_A and (slot == 1 or mode)
    p.extend([IDLE] * DELAYS[i % 4] + [QUERY_XOR if parity else QUERY_A + slot])
    return p


def _draw(key, cell, i):
    rng = Random(f"pending/v4/locked/{key}/{cell}/{i}")
    slot, choices = _design(cell, i % 32)
    pattern = _pattern(cell, i, slot, rng.choice(choices), rng.randrange(2))
    words = [[], []]
    for token in pattern:
        if isinstance(token, range):
            token = rng.choice(token)
        if isinstance(token, tuple):
            words[0].append(token[0])
            words[1].append(token[1])
        else:
            for w in words:
                w.append(token)
    block = Random(f"orientation/v4/locked/{key}/{cell}/{i // 32}")
    direction = (i % 32).bit_count() % 2 ^ block.randrange(2)
    if trace(words[0])[-1] != 1 + direction:
        words.reverse()
    return dict(cell=cell, index=i, words=words, delay=DELAYS[i % 4])


def generate(split, key, n):
    groups = previous.generate(split, f"v4/{key}", n)
    if split == "locked":
        groups.extend(_draw(key, c, i) for c in PRIMARY for i in range(n))
    return groups


def _inspect(w):
    """Find actual armed edits and the probe exposing omission of each one."""
    if any(type(x) is not int or not 0 <= x <= RESET for x in w):
        raise ValueError("invalid input event")
    state, ops, visible = 0, [], []
    for j, event in enumerate(w):
        before = state
        state, action = _ROWS[state][event]
        if event in EDITS and _ROWS[before][CANCEL][0] != before:
            ops.append(event)
            # Compare the executed edit with consumption without a data change.
            # All scheduled intervening events up to the read are read-only.
            after = _ROWS[state]
            skipped = _ROWS[_ROWS[before][CANCEL][0]]
            seen = False
            for read in w[j+1:]:
                if read not in _READS:
                    break
                if after[read][1] != skipped[read][1]:
                    seen = True
                    break
            visible.append(seen)
    return tuple(ops), visible, action


def _audit_pair(group, cell, i, counts):
    if (set(group) != {"cell", "index", "delay", "words"} or group["cell"] != cell or
            type(group["index"]) is not int or group["index"] != i or
            type(group["delay"]) is not int or group["delay"] != DELAYS[i % 4] or
            len(group["words"]) != 2):
        raise ValueError("wrong group or metadata")
    x, y = group["words"]
    if not 1 <= len(x) == len(y) <= 127:
        raise ValueError("invalid history length")
    a, vx, left = _inspect(x)
    b, vy, right = _inspect(y)
    ops = a[-6:]
    slot, choices = _design(cell, i % 32)
    sizes = [6, 7] if cell == "rearm" else [6, 6]
    if (sorted((len(a), len(b))) != sizes or ops not in choices or ops != b[-6:] or
            sorted((left, right)) != [1, 2] or
            not all(u or v for u, v in zip(vx[-6:], vy[-6:])) or
            (len(vx) == 7 and not vx[0]) or (len(vy) == 7 and not vy[0])):
        raise ValueError("bad active edit order, probe or answer")
    # Rebuild all fixed positions from observed operations and the first bit.
    bit = x[6 - i // 16 % 2 if cell == "relay" else 1] & 1
    pattern = _pattern(cell, i, slot, ops, bit)
    if len(x) != len(pattern):
        raise ValueError("wrong layout length")
    for u, v, token in zip(x, y, pattern):
        if isinstance(token, tuple):
            if {u, v} != set(token):
                raise ValueError("invalid counterfactual cue")
        elif u != v or not (u in token if isinstance(token, range) else u == token):
            raise ValueError("wrong shared context")
    for k, v in (("delay", group["delay"]), ("first_edit", ops[0]), ("last_edit", ops[-1]),
                 ("query", x[-1]), ("first_answer", left),
                 ("active_edits", len(a) + len(b)), ("visible_edits", sum(vx) + sum(vy))):
        counts.setdefault(k, Counter())[str(v)] += 1


def audit(groups, split, n):
    if type(n) is not int or n < 32 or n % 32:
        raise ValueError("groups per cell must be a positive multiple of 32")
    if split != "locked":
        return previous.audit(groups, split, n)
    if len(groups) != len(CELLS) * n:
        raise ValueError("wrong group count")
    cut = len(previous.CELLS) * n
    balance = previous.audit(groups[:cut], split, n)["balance"]
    seen, digest = set(), sha256()
    for pos, group in enumerate(groups):
        if pos >= cut:
            cell = CELLS[pos // n]
            _audit_pair(group, cell, pos % n, balance.setdefault(cell, {}))
        for word in group["words"]:
            raw = bytes(word)
            if raw in seen:
                raise ValueError("repeated history")
            seen.add(raw)
            digest.update(bytes([len(raw)]) + raw)
    for c in PRIMARY:
        if balance[c]["first_answer"] != {"1": n//2, "2": n//2}:
            raise ValueError("unbalanced first answers")
    return dict(groups=len(groups), episodes=len(seen), ticks=sum(map(len, seen)),
                counts={c: n for c in balance}, sha256=digest.hexdigest(), balance=balance)
