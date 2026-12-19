"""Construct exact Mealy certificates for the pending-edit task."""

from itertools import combinations

from counterpoint.witness import merge, minimize, product, reachable, replay


def build(rows):
    """Take the reachable quotient and record one shortest separator per pair."""
    inputs = range(13)
    reduced = minimize(rows, inputs)
    count, mismatch = product(rows, reduced, inputs)
    if mismatch:
        raise ValueError(f"quotient disagreement: {mismatch}")
    words = reachable(reduced, inputs)
    separators = []
    for left, right in combinations(range(len(reduced)), 2):
        _, suffix = product(reduced, reduced, inputs, (left, right))
        if not suffix:
            raise ValueError("quotient contains equivalent states")
        separators.append([left, right, suffix])

    # Collapse the two empty memories. A short query alone cannot expose this.
    armed = reduced[0][4][0]
    if armed == 0:
        raise ValueError("ARM failed to distinguish empty histories")
    broken = merge(reduced, 0, armed)
    _, failure = product(reduced, broken, inputs)
    if not failure:
        raise ValueError("negative control did not fail")
    return {
        "format": "counterpoint-pending-v2",
        "machine": [[list(cell) for cell in row] for row in reduced],
        "reachable_product": count,
        "prefixes": [words[i] for i in range(len(reduced))],
        "separators": separators,
        "negative": {"keep": 0, "remove": armed,
                     "trace": replay(reduced, broken, failure)},
    }
