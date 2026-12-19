# COUNTERPOINT 5 paired comparisons

## What counts as one win

Compare Targeted and one peer on the same training seeds, complete pairs and
budget within a panel. Both histories must be correct at every tick. Within a
seed, subtract the paired outcomes and average separately in braid, burst,
latch and partial. Give each family one quarter of the weight. A strictly
positive average is a win, zero a tie and a negative average a loss. The
historical families have separate `by_cell` results. They contribute no weight
to the primary mean. Integer counts with a common denominator protect ties
from rounding.

The reported gain averages these seed differences, including ties. The
`per_seed` and `leave_one_out` arrays use the training-seed order. Each value
of the second array omits one seed. The raw `only_targeted` and
`only_baseline` counts describe individual discordant seed–pair outcomes.
These observations share controllers and layouts. The separate `exact_counts`
comparison uses reachable product equivalence over all possible inputs.
Neither set of counts enters the seed win test.

## Why report two tests

When the peer solves every layout for a seed, even a perfect candidate can
only tie it. The new test measures which method wins when their seed scores
differ and limits the total risk of a loss. The historical test continues
to count wins over every seed. A pass on one can coexist with a failure on
the other.

For both tests, each of the four family means and the lower endpoint of the
crossed two-sided 95% interval must be strictly positive. Write W, T and L for
wins, ties and losses, N for their sum and D for W + L.

| Test | Additional requirements for each paired comparison |
| --- | --- |
| `strict` | W / N ≥ 80%. At 512 seeds this requires 410 wins. |
| `consistent` | D / N ≥ 10%, W / D ≥ 80%, lower confidence bound for W / D > 50%, upper confidence bound for L / N ≤ 5%. |

At 512 seeds the new test requires at least 52 informative seeds and permits
at most 17 losses. The denominators differ deliberately. A tie stays in the
loss-rate denominator. With no informative seeds the conditional win share
and its bound are null and the new test fails. Each panel requires the
specified comparison with Matched to pass at both one and two replay units.
Promotion has separate requirements in the protocol.

## Uncertainty

The two proportions use one-sided 95% Clopper–Pearson bounds. For x successes
in n trials, the lower bound solves P(X ≥ x) = 0.05 for the binomial probability,
with lower bound zero at x = 0. The upper bound is one minus the lower bound
for n − x successes. [The implementation](../pinpoint/stats.py) inverts the
tails by bisection. The binomial model treats training seeds as independent
draws conditional on these layouts. The conditional win bound also conditions
on the observed number of informative seeds.

The gain intervals reuse [paired stratified resampling](v4-stats.md). Sample
layouts within each new family and use one common seed draw across families.
Each contrast keeps paired outcomes together. The layout-only interval
holds the trained panel fixed, the seed-only interval holds layouts fixed
and the crossed interval resamples both. Linear percentiles at 2.5% and
97.5% give each reported interval. These bounds describe the simulated
design. They do not supply simultaneous coverage across all diagnostic
comparisons.

Run `python -m unittest discover -s tests -p test_pinpoint_stats.py` to check
the binomial tails, threshold boundaries, exact ties and paired dependence.
