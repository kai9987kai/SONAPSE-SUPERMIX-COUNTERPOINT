"""Exact Cold identification limits. No campaign artifacts or learner calls."""
from collections import Counter
from functools import cache
from itertools import permutations
import json
from random import Random

if __package__:
    from .audit_horizon import Predictor, STABLE, check, decode, product
else:
    from audit_horizon import Predictor, STABLE, check, decode, product


def bindings():
    """One hypothetical device for each permutation of the four unknown commands."""
    commands = (4, 5, 6, 8)
    for arrangement in permutations(commands):
        key = list(range(9))
        for position, command in zip(commands, arrangement):
            key[position] = command
        yield tuple(key)


def verify_leaders(predictor, leaders):
    """A leaf's predicted leader is exactly correct for one of the 24 devices."""
    expected = {i for i in range(len(predictor.programs)) if leaders & (1 << i)}
    identified = set()
    for key in bindings():
        exact = [i for i in expected if not product(decode(predictor.table(i, key)))[1]]
        check(len(exact) == 1, "each binding must have exactly one correct leader")
        identified.update(exact)
    check(len(expected) == 24 and expected == identified, "leaders and bindings differ")


def split(mask, answers):
    """Partitions can ignore answer names but must retain all compatible rows."""
    return tuple(sorted(mask & group for group in answers if mask & group))


def analyze():
    p = Predictor()
    leaders = p.weights[max(p.weights)]
    verify_leaders(p, leaders)
    menu = tuple(q for q in p.votes if q[:2] not in STABLE)
    arity = Counter(len(split(leaders, p.votes[q])) for q in menu)
    check(max(arity) == 2, "binary upper bound does not apply")
    parts = {split(p.all, p.votes[q]) for q in menu}
    modal = {split(leaders, part) for part in parts}

    @cache
    def optimum(mask, depth):
        if depth == 0 or mask.bit_count() == 1:
            return 1
        # Previously purchased questions are constant on the current support.
        return max(sum(optimum(k, depth-1) for k in groups)
                   for test in modal if len(groups := split(mask, test)) > 1)

    def collision(groups):
        # Minimize squared branch mass to maximize weighted Gini disagreement.
        return sum(sum(w * (rows & k).bit_count() for w, rows in p.weights.items())**2
                   for k in groups)

    @cache
    def greedy(mask, peak):
        options = {split(mask, test) for test in parts}
        if peak:
            def imbalance(groups):
                return sum((k & leaders).bit_count()**2 for k in groups)
            smallest = min(map(imbalance, options))
            options = {g for g in options if imbalance(g) == smallest}
        scores = {g: collision(g) for g in options}
        best = min(scores.values())
        return {g for g, score in scores.items() if score == best}

    @cache
    def bounds(mask, depth, peak):
        """Allow independent Gini tie choices in each branch for outer bounds."""
        if depth == 0 or (mask & leaders).bit_count() == 1:
            return 1, 1
        totals = []
        for groups in greedy(mask, peak):
            # A Gini purchase can split the tail yet keep every leader together.
            # It still consumes one answer. Preserve the tail for subsequent Gini.
            sub = [bounds(k, depth-1, peak) for k in groups if k & leaders]
            totals.append((sum(lo for lo, _ in sub), sum(hi for _, hi in sub)))
        return min(lo for lo, _ in totals), max(hi for _, hi in totals)

    def fixed_menu(seed):
        """Use one menu for all devices. This seed never selects a binding."""
        order = list(menu)
        Random(seed ^ 0x51A7).shuffle(order)
        layer, counts = [p.all], []
        for _ in range(4):
            after = []
            for mask in layer:
                if (mask & leaders).bit_count() == 1:
                    after.append(mask)
                    continue
                best = greedy(mask, False)
                chosen = next(g for q in order if (g := split(mask, p.votes[q])) in best)
                after.extend(k for k in chosen if k & leaders)
            layer = after
            counts.append(len(layer))
        return counts

    witnesses = {str(seed): fixed_menu(seed) for seed in (0, 5)}
    checkpoints = {}
    for depth in (2, 4):
        ceiling = optimum(leaders, depth)
        lo, hi = bounds(p.all, depth, False)
        peak_lo, peak_hi = bounds(p.all, depth, True)
        observed = {values[depth-1] for values in witnesses.values()}
        check(observed == {lo, hi}, "fixed orders did not witness both bounds")
        check(ceiling == 2**depth, "the binary bound was not attained")
        checkpoints[str(depth // 2)] = dict(
            answers=depth, exact_ceiling=ceiling, entropy_min=lo, entropy_max=hi,
            peak_min=peak_lo, peak_max=peak_hi, gap_over_entropy=[ceiling-hi, ceiling-lo])
    return dict(scope="Cold exact identification under uniform hypothetical bindings",
                programs=len(p.programs), bindings=leaders.bit_count(),
                eligible_questions=len(menu), modal_answer_counts=dict(sorted(arity.items())),
                distinct_modal_splits=len(modal)-1, by_replay=checkpoints,
                entropy_by_answer_for_fixed_menu_seed=witnesses)


if __name__ == "__main__":
    print(json.dumps(analyze(), indent=2))
