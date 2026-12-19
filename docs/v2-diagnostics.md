# Pending edits · diagnostics

Each seed faces the same 384 paired layouts per cell. The three shifts contribute 1,152 pairs. A complete pair has no error at any tick in either history. The figures below are descriptive, except for the registered 16-update comparison. Differences are targeted minus predictive in percentage points.

## Does the comparison hold at other budgets?

| Updates | Labels | Targeted | Predictive | Gap | Seeds W / T / L | Only targeted | Only predictive |
|---|---:|---:|---:|---:|---:|---:|---:|
| 4 | 161 | 16.95% | 8.37% | +8.59 | 7 / 1 / 2 | 1304 | 315 |
| 8 | 169 | 21.68% | 9.64% | +12.03 | 8 / 0 / 2 | 1931 | 545 |
| 16 | 185 | 23.80% | 13.54% | +10.26 | 5 / 3 / 2 | 1627 | 445 |
| 32 | 217 | 37.89% | 30.30% | +7.60 | 5 / 4 / 1 | 1397 | 522 |

The last two columns count seed–layout combinations where just one method solved the pair. Repeated layouts, budgets and training seeds do not supply extra independent groups.

### Complete pairs gained or lost within each seed

| Seed | 4 updates | 8 updates | 16 updates | 32 updates |
|---|---:|---:|---:|---:|
| 113 | +99 | +233 | +134 | +431 |
| 127 | -177 | -156 | -156 | +0 |
| 139 | +418 | +418 | +465 | -378 |
| 151 | +13 | -152 | -71 | +72 |
| 163 | +0 | +40 | +0 | +0 |
| 179 | +26 | +26 | +0 | +0 |
| 193 | +435 | +640 | +640 | +447 |
| 211 | +163 | +259 | +0 | +0 |
| 223 | +36 | +64 | +64 | +141 |
| 239 | -24 | +14 | +106 | +162 |

At 16 updates the paired gain ranges from -13.54 to +55.56 points across seeds. Resampling seeds together with layouts gives a sensitivity interval of [-1.04, +23.70] points. It includes zero. Do not generalize the panel mean to all training schedules.

## Complete-pair rates by composition and update budget

| Arm | Cell | 4 | 8 | 16 | 32 |
|---|---:|---:|---:|---:|---:|
| targeted | id | 38.57% | 42.60% | 44.95% | 58.05% |
| targeted | unknown | 61.46% | 64.40% | 66.74% | 74.66% |
| targeted | chain | 16.22% | 21.98% | 24.14% | 37.21% |
| targeted | interrupt | 18.12% | 23.02% | 27.06% | 42.66% |
| targeted | transfer | 16.51% | 20.03% | 20.21% | 33.80% |
| predictive | id | 34.09% | 35.23% | 41.41% | 52.16% |
| predictive | unknown | 55.00% | 57.19% | 63.10% | 73.93% |
| predictive | chain | 6.04% | 8.07% | 12.40% | 29.61% |
| predictive | interrupt | 14.06% | 15.86% | 23.23% | 38.78% |
| predictive | transfer | 5.00% | 5.00% | 5.00% | 22.50% |

## All methods on the three shifts

| Arm | 4 | 8 | 16 | 32 | Terminal at 16 | Exact at 16 | Exact at 32 |
|---|---:|---:|---:|---:|---:|---:|---:|
| targeted | 16.95% | 21.68% | 23.80% | 37.89% | 29.73% | 0 | 1 |
| predictive | 8.37% | 9.64% | 13.54% | 30.30% | 23.52% | 0 | 1 |
| shortest | 13.96% | 23.56% | 24.75% | 31.76% | 30.13% | 0 | 0 |
| adaptive | 5.84% | 12.01% | 15.23% | 30.82% | 24.56% | 0 | 1 |
| coverage | 7.66% | 9.90% | 14.61% | 22.91% | 23.97% | 0 | 0 |
| original | 5.00% | 5.32% | 7.50% | 11.96% | 19.90% | 0 | 0 |
| uniform | 7.26% | 7.69% | 8.65% | 10.30% | 24.36% | 0 | 0 |
| plain | 6.35% | 6.35% | 6.35% | 6.35% | 24.51% | 0 | 0 |

Exact counts refer to full finite-domain output equivalence from reset. The independent checker exhausts the reachable product or returns a shortest failing word. Exact tables by seed, arm and budget are 127 targeted (32), 127 predictive (32), 127 adaptive (32).

The shortest-residual ablation outscored targeted at these update counts (8, 16). It was outside the validation pool. Neither changing the comparator nor switching to a different budget after observing these scores would be a fresh test.

## First visible errors at 16 updates

| Arm | Wrong bit | False abstention | Answered unset | Before end | At end |
|---|---:|---:|---:|---:|---:|
| targeted | 11,344 | 650 | 0 | 7,903 | 4,091 |
| predictive | 13,734 | 1,576 | 0 | 10,648 | 4,662 |
| shortest | 11,527 | 626 | 0 | 7,311 | 4,842 |
| adaptive | 13,449 | 1,202 | 0 | 10,945 | 3,706 |
| coverage | 13,336 | 1,576 | 0 | 10,618 | 4,294 |
| original | 16,364 | 2,498 | 0 | 14,702 | 4,160 |
| uniform | 17,369 | 1,637 | 0 | 15,818 | 3,188 |
| plain | 18,842 | 1,254 | 0 | 17,356 | 2,740 |

Counts cover 23,040 shifted history evaluations per method across seeds. Each history with an error contributes once by kind and once by timing. A wrong bit confuses LEFT and RIGHT. False abstention returns UNKNOWN despite a known value. Answered unset returns a bit when UNKNOWN was required. The first wrong action need not locate the earlier faulty transition. Correct histories are omitted.

### Terminal abstention on the missing-information pairs

| Arm | Correct UNKNOWN | False UNKNOWN | Both final | Both complete |
|---|---:|---:|---:|---:|
| targeted | 3,359/3,840 | 85/3,840 | 66.74% | 66.74% |
| predictive | 3,252/3,840 | 170/3,840 | 63.10% | 63.10% |
| shortest | 3,293/3,840 | 85/3,840 | 68.07% | 68.07% |
| adaptive | 3,373/3,840 | 161/3,840 | 65.47% | 65.47% |
| coverage | 3,246/3,840 | 170/3,840 | 63.67% | 63.67% |
| original | 3,237/3,840 | 312/3,840 | 59.87% | 59.87% |
| uniform | 3,471/3,840 | 2,032/3,840 | 34.22% | 34.22% |
| plain | 3,471/3,840 | 1,910/3,840 | 37.84% | 37.84% |

Each pair here has one unknown and one answerable member. The two counts refer to their respective final questions, repeated across seeds. Both scores coincide for every method on this cell. They diverge on the shifts.

## Query cost at 16 updates

| Arm | Labels | Unique words | Mean ticks | Tick range |
|---|---:|---:|---:|---:|
| targeted | 185 | 184–185 | 766.2 | 741–782 |
| predictive | 185 | 184–185 | 767.8 | 739–792 |
| shortest | 185 | 184–185 | 771.8 | 739–800 |
| adaptive | 185 | 184–185 | 765.0 | 741–777 |
| coverage | 185 | 184–185 | 770.8 | 741–794 |
| original | 185 | 184–185 | 767.8 | 739–792 |
| uniform | 185 | 184–185 | 767.8 | 739–792 |
| plain | 185 | 184–185 | 746.2 | 721–766 |

Equal label counts allow different word lengths. Ticks include all input events in each charged query, including repeats. They exclude offline hypothesis search and evaluation. The [CSV](v2-cells.csv) repeats fit cost and equivalence fields on each cell for a given seed, method and budget. Count them once per artifact. The word_lengths column lists length × frequency. Witness entries are event IDs. An empty witness means equivalence.

Rebuild with `python -m tools.v2_diagnostics` from the [sealed receipt](../runs/v2/receipt.json).
