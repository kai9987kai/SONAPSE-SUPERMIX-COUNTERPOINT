# Paired uncertainty in COUNTERPOINT 3

Each call to [contrast](../frontier/stats.py) compares one candidate with one
peer on a single metric at a fixed budget. Supply two Boolean matrices with the
same training seeds in rows and the same layout pairs in columns, plus one cell
name per column. Alignment is a responsibility of the caller. A true score means
the method passed the **whole pair** under the chosen metric. Individual ticks
and twins stay together throughout.

The campaign records the actual method names in `candidate` and `comparator`.
In the restricted-menu diagnostic, the `targeted` and `only_targeted` fields
refer to the Paired candidate. In the other contrasts the candidate is Targeted.

## Reading a contrast

Subtract the peer score from the targeted score within each seed and layout.
For each seed, average those differences separately in `chain`, `interrupt`
and `transfer`, then give each cell one third of the weight. Average over seeds
to get `gain`. Use the same weighting for `targeted` and `baseline`. Values are
fractions, so a gain of 0.03 means three percentage points.

* `by_cell` gives each available cell's mean difference. `cascade`, `id` and
  `unknown` are separate diagnostics and have zero weight in the primary gain.
* `per_seed` and `leave_one_out` follow input row order. Entry i of the latter
  averages the gains from every seed except i. The function needs at least two
  seeds.
* `wins`, `ties` and `losses` count seeds with positive, zero and negative
  primary gain. A shared integer denominator makes exact ties stable even when
  the three cells contain different numbers of layouts.
* `only_targeted` and `only_baseline` count discordant seed–layout observations
  across the three primary cells. Each observation contributes one count.
  These are descriptive totals. Reuse of the same layouts and controllers
  creates dependence. When cell sizes differ, subtracting the raw counts and
  dividing by all observations can disagree with the equally weighted gain.

## Three paired 95% bootstrap intervals

| Field | What changes in each replicate | What stays fixed |
| --- | --- | --- |
| `ci95` | Draw the original number of layouts with replacement independently within each primary cell. Share each layout draw across seeds. | Observed training seeds |
| `seed95` | Draw the original number of seeds with replacement. Use the same seed counts for all cells. | Observed layouts |
| `crossed95` | Combine both draws and weight each seed–layout difference by the product of its two multiplicities. | Cell definitions and equal weights |

All three use the linear 2.5th and 97.5th percentiles of replicate gains.
The first interval describes layout uncertainty conditional on the trained
panel. Check the other two for sensitivity to training randomness, especially
when a positive layout interval coincides with many seed losses. The layout
bootstrap treats layouts as exchangeable within a cell. It can vary the mix
of subtypes that the generator balances by design. These intervals describe
the simulated task and include no adjustment for searching across comparators,
metrics or budgets. Protocol decisions are made outside this function.

## Reproduction

NumPy's `SeedSequence(seed)` spawns four streams in order for training seeds,
chain, interrupt and transfer. Computation uses chunks of 256 replicates.
If at most one in sixteen layout columns is distinct, the implementation
groups identical vectors of signed gains across seeds in order of first
appearance. It draws multinomial counts with probabilities proportional to
their original frequencies. Otherwise it draws layout indices uniformly and
counts occurrences. Both procedures sample the same distribution over paired
gain vectors. The exact random sequences can differ across representations.

The [tests](../tests/test_frontier_stats.py) compare the dense implementation
to explicit panel resampling, verify grouped probabilities and exercise a case
where only the crossed interval reveals seed–layout interaction. Run them with
`python -m unittest discover -s tests -p test_frontier_stats.py`.

After the locked run is sealed, run
`python tools/audit_frontier.py --run runs/v3`. This independent check reads
the registered files, checkpoint hashes, selection, measured labels and costs.
It checks the scores recoverable from every archived case record. At budget 16
it also executes Targeted, Predictive, Random and the validation winner one
tick at a time against the independent reference. It checks first errors,
terminal answers, tick totals, point estimates and the decision. The audit
uses the recorded interval endpoints. Reproducing the bootstrap samples and
training heuristics belongs to the full campaign verification.
