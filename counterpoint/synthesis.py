"""Bounded Mealy synthesis from labelled access-word experiments, stdlib only."""

from . import events as e
from .world import EMPTY, tick

ALPHABET = range(len(e.EVENTS))
PROBES = (e.QUERY_A, e.QUERY_B, e.QUERY_XOR)
ACCESS = ((), (e.SET_A0,), (e.SET_A1,), (e.SET_B0,), (e.SET_B1,)) + tuple(
    (a, b) for a in (e.SET_A0, e.SET_A1) for b in (e.SET_B0, e.SET_B1)
)


def _answer(word):
    """Run a fresh episode. Only the final action is observed by the learner."""
    state = EMPTY
    for event in word:
        state, action = tick(state, event)
    return action


def _experiments():
    for prefix in ACCESS:
        for event in ALPHABET:
            successor = prefix + (event,)
            yield successor
            for probe in PROBES:
                yield successor + (probe,)


def _observations(words, answer):
    # Order anchors first so their immediate incompatibilities prune early.
    rows = {prefix: {} for prefix in ACCESS}
    for word in words:
        outputs = rows.setdefault(word[:-1], {})
        action = answer(word)
        if outputs.setdefault(word[-1], action) != action:
            raise ValueError(f"inconsistent terminal labels for {word}")
    return rows


def _search(rows, bound):
    """Try every consistent state assignment up to renaming, stopping at a model."""
    prefixes = tuple(rows)  # Parents precede their children by construction.
    assignment = {}
    stats = {"bound": bound, "nodes": 0, "attempts": 0}

    def visit(used, outputs, edges):
        stats["nodes"] += 1
        if len(assignment) == len(prefixes):
            # Every colour has an anchor on this task. No free cells remain.
            return [[(edges[s, x], outputs[s, x]) for x in ALPHABET]
                    for s in range(used)]

        word = prefixes[len(assignment)]
        incoming = (assignment[word[:-1]], word[-1]) if word else None
        # IDs in order of first use, with at most one fresh ID at each node.
        for state in range(min(bound, used + 1)):
            stats["attempts"] += 1
            if incoming in edges and edges[incoming] != state:
                continue
            if any(outputs.get((state, x), y) != y for x, y in rows[word].items()):
                continue

            assignment[word] = state
            emitted = outputs | {(state, x): y for x, y in rows[word].items()}
            following = edges | {incoming: state} if word else edges
            model = visit(max(used, state + 1), emitted, following)
            del assignment[word]
            if model is not None:
                return model
        return None

    table = visit(0, {}, {})
    stats["status"] = "unsat" if table is None else "sat"
    return table, stats


def solve():
    """Return the first feasible table and deterministic experiment/search counts."""
    words = tuple(_experiments())
    observations = _observations(words, _answer)
    bounds = []
    for bound in range(1, len(ACCESS) + 1):
        table, stats = _search(observations, bound)
        bounds.append(stats)
        if table is not None:
            return table, {
                "states": len(table),
                "charged_labels": len(words),
                "distinct_words": len(set(words)),
                "ticks": sum(map(len, words)),
                "prefixes": len(observations),
                "nodes": sum(b["nodes"] for b in bounds),
                "bounds": bounds,
            }
    raise RuntimeError("no model within the nine-state synthesis bound")
