"""Independently verify a v2 certificate and optionally compare a CPT1 table."""

import argparse
from collections import Counter, deque
import itertools
import json
from pathlib import Path

ALPHABET = range(13)
# Encode the registers by the action they would emit. The latch starts off.
EMPTY = (3, 3, False)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _advance(state, x):
    a, b, flag = state
    if x == 12:
        return EMPTY, 0
    if x in (9, 10, 11):
        parity = 3 if 3 in (a, b) else 1 + int(a != b)
        return state, (a, b, parity)[x-9]
    if x in (0, 1):
        a = x + 1
    elif x in (2, 3):
        b = x - 1
    elif x in (4, 5):
        flag = x == 4
    elif x in (6, 7):
        if flag and x == 6:
            a, b = b, a
        elif flag and a != 3:
            a = 3 - a
        flag = False
    return (a, b, flag), 0


def _validate(rows):
    require(isinstance(rows, (list, tuple)) and rows, "missing rows")
    for row in rows:
        require(isinstance(row, (list, tuple)) and len(row) == 13, "bad row width")
        for cell in row:
            require(isinstance(cell, (list, tuple)) and len(cell) == 2, "bad cell")
            nxt, out = cell
            require(type(nxt) is int and 0 <= nxt < len(rows), "bad state ID")
            require(type(out) is int and 0 <= out <= 3, "bad output ID")


def product(rows):
    """Reachable product count and shortest differing word, or [] on parity."""
    _validate(rows)
    queue = deque([(EMPTY, 0, [])])
    seen = {(EMPTY, 0)}
    while queue:
        values, state, path = queue.popleft()
        for x in ALPHABET:
            after, expected = _advance(values, x)
            nxt, actual = rows[state][x]
            if expected != actual:
                return len(seen), path + [x]
            if (after, nxt) not in seen:
                seen.add((after, nxt))
                queue.append((after, nxt, path + [x]))
    return len(seen), []


def _word(word):
    require(isinstance(word, list) and all(type(x) is int and x in ALPHABET for x in word),
            "invalid word")


def _outputs(state, word):
    result = []
    for x in word:
        state, action = _advance(state, x)
        result.append(action)
    return result


def _separators(rows, prefixes, entries):
    require(len(rows) == len(prefixes) == 18, "wrong number of states or access words")
    values = []
    for i, prefix in enumerate(prefixes):
        _word(prefix)
        state, actual = EMPTY, 0
        for x in prefix:
            state, _ = _advance(state, x)
            actual = rows[actual][x][0]
        require(actual == i, "unreachable claimed state")
        values.append(state)
    pending = set(itertools.combinations(range(18), 2))
    lengths = Counter()
    for i, j, suffix in entries:
        require(type(i) is int and type(j) is int and (i, j) in pending, "bad state pair")
        pending.remove((i, j))
        _word(suffix)
        require(1 <= len(suffix) <= 3, "invalid separator length")
        a, b = values[i], values[j]
        require(_outputs(a, suffix) != _outputs(b, suffix), "failed separator")
        # Exhaustion over the actual task, independent of the producer's BFS.
        for k in range(1, len(suffix)):
            for w in itertools.product(ALPHABET, repeat=k):
                require(_outputs(a, w) == _outputs(b, w), "separator is not shortest")
        lengths[str(len(suffix))] += 1
    require(not pending, "missing separator")
    return dict(sorted(lengths.items()))


def _negative(rows, negative):
    drop = rows[0][4][0]
    require(drop > 0 and type(negative["keep"]) is int and type(negative["remove"]) is int
            and negative["keep"] == 0 and negative["remove"] == drop, "invalid merge")
    broken = [[(0 if s == drop else s - int(s > drop), y) for s, y in row]
              for i, row in enumerate(rows) if i != drop]
    _, word = product(broken)
    ref = other = 0
    trace = []
    for x in word:
        ref, expected = rows[ref][x]
        other, observed = broken[other][x]
        trace.append([x, ref, expected, other, observed])
    supplied = negative["trace"]
    require(trace and supplied == trace and all(type(v) is int for row in supplied for v in row),
            "negative replay inconsistent with shortest failure")
    return word


def verify(proof):
    require(proof["format"] == "counterpoint-pending-v2", "wrong certificate version")
    rows = proof["machine"]
    count, mismatch = product(rows)
    require(not mismatch, f"incorrect task semantics at {mismatch}")
    require(type(proof["reachable_product"]) is int and proof["reachable_product"] == count,
            "product size disagrees")
    depths = _separators(rows, proof["prefixes"], proof["separators"])
    return {"minimum_states": len(rows), "product_states": count,
            "separator_lengths": depths, "wrong_merge": _negative(rows, proof["negative"])}


def decode(data):
    require(len(data) >= 8 and data[:4] == b"CPT1" and data[5:8] == bytes([13, 0, 0]),
            "invalid CPT1 header")
    n = data[4]
    require(1 <= n <= 39 and len(data) == 8 + 26 * n, "invalid CPT1 size")
    rows = [[tuple(data[k:k+2]) for k in range(8+26*i, 34+26*i, 2)] for i in range(n)]
    _validate(rows)
    require(all(row[12] == (0, 0) for row in rows), "invalid RESET")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proof", type=Path)
    parser.add_argument("--candidate", type=Path)
    args = parser.parse_args()
    try:
        result = verify(json.loads(args.proof.read_bytes()))
        if args.candidate:
            size, failure = product(decode(args.candidate.read_bytes()))
            require(not failure, f"candidate shortest disagreement at {failure}")
            result["candidate_product_states"] = size
    except (KeyError, IndexError, TypeError, ValueError, OSError) as error:
        parser.exit(1, f"verification failed: {error}\n")
    print(json.dumps(result))
