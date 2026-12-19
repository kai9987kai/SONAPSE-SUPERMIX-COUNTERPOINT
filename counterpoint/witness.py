"""Generate finite certificates. Run with python -m counterpoint.witness."""

import argparse
from collections import deque
from itertools import combinations
import json
from pathlib import Path

from . import events as e
from . import oracle

FULL = tuple(range(len(e.EVENTS)))
SINGLE = (e.SET_A0, e.SET_A1, e.DRAFT_A0, e.DRAFT_A1, e.DISTRACTOR, e.QUERY_A, e.RESET)


def reachable(machine, alphabet=FULL):
    """Shortest access words for states reachable from ID zero."""
    words = {0: []}
    queue = deque([0])
    while queue:
        state = queue.popleft()
        for x in alphabet:
            nxt, _ = machine[state][x]
            if nxt not in words:
                words[nxt] = words[state] + [x]
                queue.append(nxt)
    return words


def minimize(machine, alphabet=FULL):
    """Refine reachable Mealy rows by outputs and successor blocks to a fixed point."""
    states = sorted(reachable(machine, alphabet))
    block = dict.fromkeys(states, 0)
    while True:
        classes = {}
        updated = {}
        for s in states:
            signature = tuple((out, block[nxt]) for nxt, out in
                              (machine[s][x] for x in alphabet))
            updated[s] = classes.setdefault(signature, len(classes))
        if updated == block:
            break
        block = updated

    result = [[(0, e.WAIT)] * len(e.EVENTS) for _ in classes]
    for state, i in block.items():
        for x in alphabet:
            nxt, action = machine[state][x]
            result[i][x] = (block[nxt], action)
    return result


def product(reference, candidate, alphabet=FULL, start=(0, 0)):
    """Return reachable pair count and shortest output mismatch, or None on parity."""
    queue = deque([(start, [])])
    seen = {start}
    while queue:
        (a, b), word = queue.popleft()
        for x in alphabet:
            u, expected = reference[a][x]
            v, actual = candidate[b][x]
            if expected != actual:
                return len(seen), word + [x]
            if (u, v) not in seen:
                seen.add((u, v))
                queue.append(((u, v), word + [x]))
    return len(seen), None


def merge(machine, keep, remove):
    """Keep the first row, redirect the removed row's incoming edges, then compact."""
    live = [i for i in range(len(machine)) if i != remove]
    index = {old: new for new, old in enumerate(live)}
    index[remove] = index[keep]
    return [[(index[nxt], out) for nxt, out in machine[s]] for s in live]


def replay(reference, candidate, word):
    a = b = 0
    trace = []
    for x in word:
        a, expected = reference[a][x]
        b, actual = candidate[b][x]
        trace.append([x, a, expected, b, actual])
    return trace


def _certificate(machine, prefixes, alphabet):
    separators = []
    for i, j in combinations(range(len(machine)), 2):
        _, word = product(machine, machine, alphabet, (i, j))
        if not word:
            raise RuntimeError("unseparated quotient states")
        separators.append([i, j, word])
    return {"machine": machine, "prefixes": prefixes, "separators": separators}


def _unrestricted_words(alphabet):
    original = oracle.table()
    reduced = minimize(original, alphabet)
    count, mismatch = product(original, reduced, alphabet)
    if mismatch:
        raise RuntimeError(replay(original, reduced, mismatch))
    words = reachable(reduced, alphabet)
    proof = _certificate(reduced, [words[i] for i in range(len(reduced))], alphabet)
    proof["reachable_product"] = count
    return proof


def _fork():
    # Valid traces start with a cue. There is no initial unknown query.
    latch = []
    for bit in (0, 1):
        row = [(bit, e.WAIT)] * len(e.EVENTS)
        row[e.SET_A0] = (0, e.WAIT)
        row[e.SET_A1] = (1, e.WAIT)
        row[e.QUERY_A] = (bit, e.LEFT + bit)
        latch.append(row)
    return _certificate(latch, [[e.SET_A0], [e.SET_A1]], (e.DISTRACTOR, e.QUERY_A))


def build():
    two = _unrestricted_words(FULL)
    damaged = merge(two["machine"], keep=3, remove=6)
    _, mismatch = product(oracle.table(), damaged)
    if mismatch is None:
        raise RuntimeError("negative control did not fail")
    # Same-length histories with overwritten writes, ignored drafts and a common tail.
    group = [
        [e.DRAFT_A0, e.DRAFT_A1, e.DRAFT_A0],
        [e.SET_A1, e.SET_A0, e.DRAFT_A1],
        [e.SET_A0, e.SET_A1, e.DRAFT_A0],
    ]
    return {
        "format": "counterpoint-witness-v1",
        "fork": _fork(),
        "one_slot": _unrestricted_words(SINGLE),
        "two_slot": two,
        "calibration": {
            "histories": [word + [e.DISTRACTOR] * 16 for word in group],
            "probe": [e.QUERY_A],
            "answers": [e.UNKNOWN, e.LEFT, e.RIGHT],
        },
        "negative": {"keep": 3, "remove": 6,
                     "trace": replay(oracle.table(), damaged, mismatch)},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("data/witness.json"))
    path = parser.parse_args().out
    path.write_text(json.dumps(build(), separators=(",", ":")) + "\n",
                    encoding="utf-8", newline="\n")
    print(f"Wrote {path}")
