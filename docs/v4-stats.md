# COUNTERPOINT 4 paired comparisons

Each [contrast](../focus/stats.py) compares Targeted with one peer at one
budget. Both matrices must contain Boolean pair scores, with the same training
seeds in row order and the same layout pairs in column order. The campaign
supplies one complete-trace score per pair. A single incorrect tick on either
twin loses the pair.

## Estimate and decision

Subtract each peer score from the matched Targeted score. Average those signed
differences within each seed and family. Give **relay, rearm, recovery and
masked** one quarter of the weight each. Each seed has equal weight in the
final average. The six older families appear in `by_cell` for comparison and
receive zero weight in the primary gain. Scores and gains are fractions.

For each nominated peer and budget, `gate` checks three conditions together.

1. At least 80% of paired seed gains must be strictly positive. For 256 seeds
   this requires **205 wins**. Ties stay in the denominator. Exact integer
   totals prevent rounding a cancelled difference into a win.
2. Each of the four primary families must have a strictly positive mean gain.
3. The lower endpoint of the crossed 95% interval must exceed zero.

The campaign reports all eight peers at one, two, four and eight units. Each
comparison uses 3,072 layout pairs in each of the four primary families.
Consistency requires passing all four comparisons against Weighted and
Predictive at both four and eight units. One- and two-unit results are
diagnostic.

Promotion also requires the four-unit result to clear each of Weighted,
Predictive, Random and the validation winner. For each comparison, Targeted
must gain at least ten percentage points, reach 90% complete accuracy, have a
positive layout-only lower bound and lose at most two points on each of the
familiar and missing-value cells. Inclusive thresholds allow a numerical
tolerance of 1e-12. The positive interval checks are strict.

`per_seed` preserves the input order. Each `leave_one_out` value is the average
after omitting the corresponding seed. `wins`, `ties` and `losses` count seed
gains by sign. `only_targeted` and `only_baseline` count raw discordant
seed–layout observations in the four primary families. The same seed and
layout can recur many times across that grid, so these counts do not measure
independent replication.

## Bootstrap

The [v3 resampling implementation](../frontier/stats.py) accepts a variable
number of strata. Here it uses four. For each contrast, NumPy spawns five
random streams from the configured seed. The first controls seed multiplicities.
The remaining streams follow primary family order. For each of 2,000 replicates
the algorithm draws the original number of layouts with replacement in each
family and the original number of seeds with replacement across the panel.
Each layout draw applies to both methods across every seed. The same seed
weights apply to all four families.

| Result | Varies | Holds fixed |
| --- | --- | --- |
| `ci95` | Layouts within each family | Seed panel |
| `seed95` | Training seeds | Layouts |
| `crossed95` | Both dimensions together | Family definitions and weights |

All endpoints use linear percentiles at 2.5% and 97.5%. The calculation runs
in chunks of 256 replicates. Repeated vectors of paired gains may be grouped
and drawn with multinomial probabilities equal to their observed frequencies.
This preserves the resampling distribution. Separate contrasts can have
different groupings and random draws.

These intervals describe sensitivity to the synthetic layout and seed
distributions. They allow the mix of subtypes inside a family to vary.
They do not adjust for a search across budgets, methods or tasks.

Run `python -m unittest discover -s tests -p test_focus_stats.py` to check the
four-family estimator against explicit resampling, including exact ties, arm
reversal, repeated patterns and the 204 versus 205 win boundary.

## Independent audit

After sealing, `python tools/audit_focus.py --run runs/v4` verifies the receipt,
frozen files, paid transcripts, costs and recorded successor coordinates. It
recomputes each controller's reachable product and independently runs the
validation histories to verify control selection. For the four reported
budgets it then reads archived locked terminal answers and first-error indices.
It checks recoverable counts, per-seed differences, discordances, point
estimates and the decision using the stored interval endpoints. Verifying every
locked tick and regenerating interval endpoints are tasks for the full
campaign replay. Test the audit with
`python -m unittest discover -s tests -p test_focus_audit.py`.
