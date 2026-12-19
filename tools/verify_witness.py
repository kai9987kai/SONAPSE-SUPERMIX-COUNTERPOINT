"""Standalone v1 proof checker. Uses only stdlib and the independent wire contract."""

import argparse
from collections import deque
from itertools import combinations
import json
from pathlib import Path

EMPTY = (-1, -1)
SIZES = {"fork": 2, "one_slot": 3, "two_slot": 9}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def legal(scope, slots):
    if scope == "fork":
        return (0, 1) if slots == EMPTY else (8, 9)
    if scope == "one_slot":
        return (0, 1, 4, 5, 8, 9, 12)
    if scope == "two_slot":
        return range(13)
    raise ValueError(f"unknown scope {scope!r}")


def advance(slots, token):
    """-1 means unset. Decode writes by bit operations and XOR by comparison."""
    if token < 4:
        updated = list(slots)
        updated[token >> 1] = token & 1
        return tuple(updated), 0
    if token < 9:
        return slots, 0
    if token in (9, 10):
        return slots, {-1: 3, 0: 1, 1: 2}[slots[token - 9]]
    if token == 11:
        if -1 in slots:
            return slots, 3
        return slots, 1 if slots[0] == slots[1] else 2
    return EMPTY, 0


def validate(rows):
    require(len(rows) >= 1, "no states")
    for row in rows:
        require(len(row) == 13, "bad row width")
        for nxt, out in row:
            require(type(nxt) is int and 0 <= nxt < len(rows), "bad state ID")
            require(type(out) is int and 0 <= out < 4, "bad output ID")


def check_candidate(rows, scope="two_slot"):
    """BFS of the legal product. A nonempty trace is a shortest disagreement."""
    validate(rows)
    queue = deque([(EMPTY, 0, [])])
    visited = {(EMPTY, 0)}
    while queue:
        slots, state, trace = queue.popleft()
        for token in legal(scope, slots):
            new, expected = advance(slots, token)
            nxt, observed = rows[state][token]
            ref_id = 3 * (new[0] + 1) + new[1] + 1
            path = trace + [[token, ref_id, expected, nxt, observed]]
            if expected != observed:
                return len(visited), path
            if scope == "fork" and token == 9:  # query terminates the fork
                continue
            if (new, nxt) not in visited:
                visited.add((new, nxt))
                queue.append((new, nxt, path))
    return len(visited), []


def run_word(scope, rows, word, *, access=False):
    """Check legality of each entire word, including a potentially terminal query."""
    require(isinstance(word, list), "expected a list of IDs")
    slots, state = EMPTY, 0
    actions = []
    for pos, token in enumerate(word):
        require(type(token) is int and token in legal(scope, slots), "illegal input")
        if scope == "fork" and token == 9:
            require(not access and pos + 1 == len(word), "past terminal fork query")
        slots, expected = advance(slots, token)
        state, action = rows[state][token]
        require(expected == action, f"wrong action at offset {pos}")
        actions.append(action)
    return state, actions


def domain(scope, entry):
    rows = entry["machine"]
    count, mismatch = check_candidate(rows, scope)
    require(not mismatch, f"{scope} shortest mismatch {mismatch}")
    if scope != "fork":
        require(entry["reachable_product"] == count, "incorrect product size")

    n = SIZES[scope]
    words = entry["prefixes"]
    require(len(rows) == len(words) == n, "wrong state or prefix count")
    for i, word in enumerate(words):
        reached, _ = run_word(scope, rows, word, access=True)
        require(reached == i, "prefix misses its claimed state")
    pending = set(combinations(range(n), 2))
    for i, j, suffix in entry["separators"]:
        require(type(i) is type(j) is int and (i, j) in pending, "bad or repeated pair")
        # All these domains admit immediate distinguishing queries. No shorter
        # suffix can differ because the empty suffix emits nothing.
        require(isinstance(suffix, list) and len(suffix) == 1, "expected one-step probe")
        _, a = run_word(scope, rows, words[i] + suffix)
        _, b = run_word(scope, rows, words[j] + suffix)
        require(a[-1] != b[-1], "probe did not distinguish both histories")
        pending.remove((i, j))
    require(not pending, "missing separator")
    return count


def verify(document):
    require(document["format"] == "counterpoint-witness-v1", "unknown proof version")
    sizes = {scope: domain(scope, document[scope]) for scope in SIZES}

    fixture = document["calibration"]
    require(fixture["probe"] == [9] and fixture["answers"] == [3, 1, 2], "bad probe")
    expected = [[4, 5, 4], [1, 0, 5], [0, 1, 4]]
    histories = fixture["histories"]
    require(histories == [w + [8] * 16 for w in expected], "broken matched histories")
    for word, label in zip(histories, fixture["answers"]):
        _, outputs = run_word("one_slot", document["one_slot"]["machine"],
                              word + fixture["probe"])
        require(outputs[-1] == label, "bad calibration answer")

    negative = document["negative"]
    require((negative["keep"], negative["remove"]) == (3, 6), "wrong merge")
    rows = document["two_slot"]["machine"]
    broken = [[(3 if nxt == 6 else nxt - int(nxt > 6), out) for nxt, out in row]
              for i, row in enumerate(rows) if i != 6]
    _, trace = check_candidate(broken)
    require(trace and trace == negative["trace"], "wrong shortest negative replay")
    return {"minimum_states": SIZES, "product_states": sizes, "wrong_merge": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default = Path(__file__).resolve().parents[1] / "data" / "witness.json"
    parser.add_argument("witness", nargs="?", type=Path, default=default)
    parser.add_argument("--candidate", type=Path, help="optional canonical JSON rows")
    args = parser.parse_args()
    try:
        result = verify(json.loads(args.witness.read_text(encoding="utf-8")))
        if args.candidate:
            rows = json.loads(args.candidate.read_text(encoding="utf-8"))
            size, trace = check_candidate(rows)
            require(not trace, f"candidate shortest mismatch {trace}")
            result["candidate_product_states"] = size
    except (ValueError, KeyError, IndexError, TypeError, OSError) as error:
        parser.exit(1, f"verification failed: {error}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
