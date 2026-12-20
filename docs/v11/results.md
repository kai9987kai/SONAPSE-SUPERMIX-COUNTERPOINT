# V11 paired results

**Locked sample.** 16,384 seeds, 1,081,344 unseen pairs, 2,162,688 histories and 356,122,516 reference ticks. A complete pair requires the right action at every tick of both histories. A seed wins when its controller completes more pairs than the comparator on the same suite.

[Test design](../../PROTOCOL-v11.md) · [Dashboard](../../demo/sentinel.html) · [All comparisons](comparisons.csv) · [Full budget curves](curve.csv) · [All families](family.csv) · [Overlapping wins](overlap.csv) · [Decisions](decisions.csv)

## Matched workloads

Targeted expects two inspections before the final job. Standard uses the same planner trained for zero inspections. The active row uses the forecast fixed before the run. Positive gains favor that buyer. The other forecast also ran on every case.

| Tasks | Comparison | Passes | Lowest gain (pp) | Lowest crossed endpoint (pp) | Won all eight | Tied all eight | Lost at least once |
|---|---|---:|---:|---:|---:|---:|---:|
| Inspected | Guarded | 8 / 8 | +0.050 | +0.046 | 0 | 10,433 | 627 |
| Inspected | Local | 8 / 8 | +0.097 | +0.090 | 1,201 | 9,649 | 1,978 |
| Inspected | Balanced | 6 / 8 | +0.098 | +0.091 | 693 | 9,913 | 1,568 |
| Inspected | Mean | 0 / 8 | -0.819 | -0.950 | 0 | 12,631 | 2,765 |
| Inspected | Myopic | 2 / 8 | +20.543 | +19.932 | 709 | 1,909 | 5,048 |
| Inspected | Peak | 2 / 8 | +20.543 | +19.932 | 709 | 1,909 | 5,048 |
| Inspected | Entropy | 4 / 8 | +20.441 | +19.846 | 1,960 | 2,654 | 4,034 |
| Inspected | Random | 4 / 8 | +29.637 | +28.965 | 7,090 | 1,142 | 2,419 |
| Original | Guarded | 0 / 8 | +0.035 | +0.028 | 0 | 12,091 | 700 |
| Original | Local | 8 / 8 | +0.396 | +0.371 | 717 | 9,608 | 803 |
| Original | Balanced | 0 / 8 | -0.021 | -0.040 | 0 | 12,819 | 1,292 |
| Original | Mean | 1 / 8 | -2.790 | -2.955 | 0 | 8,819 | 4,054 |
| Original | Myopic | 2 / 8 | +17.718 | +17.213 | 637 | 1,937 | 4,677 |
| Original | Peak | 2 / 8 | +17.718 | +17.213 | 637 | 1,937 | 4,677 |
| Original | Entropy | 2 / 8 | +17.666 | +17.168 | 1,890 | 2,547 | 4,614 |
| Original | Random | 2 / 8 | +25.905 | +25.343 | 6,501 | 1,137 | 3,419 |

The last three columns use the **same seed** across all eight comparisons. They omit seeds that win some and tie the rest. Passing the consistency test in every row does not require any one seed to win all eight. Methods share devices and cases across checks.

## Against Guarded

Gains and crossed 95% endpoints are percentage points (pp). Changed counts seeds with different completion totals. Share is the fraction won among those. A dash means all six conditions passed. All thresholds are applied before rounding.

| Jobs | Schedule | Replays | Buyer | Guarded | Gain | Crossed 95% | Wins / ties / losses | Changed | Share | Missed conditions |
|---|---|---:|---:|---:|---:|---|---|---:|---:|---|
| Long | Pulse | 1 | 38.384% | 38.334% | +0.050 | +0.046 to +0.054 | 1,552 / 14,552 / 280 | 11.18% | 84.72% | — |
| Long | Pulse | 2 | 75.657% | 75.554% | +0.103 | +0.097 to +0.109 | 1,761 / 14,623 / 0 | 10.75% | 100.00% | — |
| Long | Blackout | 1 | 50.849% | 50.760% | +0.089 | +0.083 to +0.094 | 2,867 / 13,392 / 125 | 18.26% | 95.82% | — |
| Long | Blackout | 2 | 67.792% | 65.539% | +2.253 | +2.021 to +2.469 | 2,107 / 14,055 / 222 | 14.22% | 90.47% | — |
| Short | Pulse | 1 | 40.048% | 39.872% | +0.175 | +0.162 to +0.189 | 1,552 / 14,552 / 280 | 11.18% | 84.72% | — |
| Short | Pulse | 2 | 76.713% | 76.271% | +0.442 | +0.420 to +0.463 | 1,761 / 14,623 / 0 | 10.75% | 100.00% | — |
| Short | Blackout | 1 | 52.143% | 51.753% | +0.390 | +0.374 to +0.407 | 2,867 / 13,392 / 125 | 18.26% | 95.82% | — |
| Short | Blackout | 2 | 69.077% | 66.701% | +2.376 | +2.147 to +2.587 | 2,107 / 14,055 / 222 | 14.22% | 90.47% | — |
| Double | Pulse | 1 | 40.232% | 39.996% | +0.236 | +0.210 to +0.262 | 2,668 / 13,238 / 478 | 19.20% | 84.81% | family |
| Double | Pulse | 2 | 76.855% | 76.820% | +0.035 | +0.028 to +0.042 | 178 / 16,206 / 0 | 1.09% | 100.00% | coverage |
| Double | Blackout | 1 | 52.392% | 52.315% | +0.077 | +0.069 to +0.085 | 762 / 15,622 / 0 | 4.65% | 100.00% | coverage |
| Double | Blackout | 2 | 67.929% | 66.627% | +1.302 | +1.125 to +1.458 | 1,289 / 14,873 / 222 | 9.22% | 85.31% | coverage |
| Single | Pulse | 1 | 47.872% | 47.302% | +0.570 | +0.522 to +0.623 | 2,668 / 13,238 / 478 | 19.20% | 84.81% | family |
| Single | Pulse | 2 | 80.691% | 80.615% | +0.076 | +0.062 to +0.092 | 178 / 16,206 / 0 | 1.09% | 100.00% | coverage |
| Single | Blackout | 1 | 58.563% | 58.371% | +0.192 | +0.174 to +0.210 | 762 / 15,622 / 0 | 4.65% | 100.00% | coverage |
| Single | Blackout | 2 | 72.198% | 71.107% | +1.091 | +0.941 to +1.229 | 1,289 / 14,873 / 222 | 9.22% | 85.31% | coverage |

The conditions require gains in every family (family), a positive crossed lower endpoint (crossed), changes on at least 10% of seeds (coverage), 80% wins among changes (share), a one-sided 95% win lower bound above 50% (win_lower) and a one-sided 95% upper loss rate no higher than 5% of all seeds (loss_upper). An empty changed set has no win share.

## Forecast and objective checks

Each cell shows the gain in pp and the consistency decision for the named buyer against the specified comparator. Mean is the inspected average without the population constraints. Balanced is V10. Both forecast choices were evaluated regardless of which one was registered.

| Jobs | Schedule | Replays | Comparator | Targeted | Standard | Mean | Balanced |
|---|---|---:|---|---:|---:|---:|---:|
| Long | Pulse | 1 | Guarded | +0.050 pass | -0.028 miss | +0.073 miss | -0.048 miss |
| Long | Pulse | 1 | Local | +0.130 pass | +0.052 miss | +0.152 miss | +0.031 miss |
| Long | Pulse | 2 | Guarded | +0.103 pass | +0.004 miss | +0.131 pass | -4.213 miss |
| Long | Pulse | 2 | Local | +12.569 pass | +12.469 miss | +12.596 pass | +8.253 miss |
| Long | Blackout | 1 | Guarded | +0.089 pass | +0.005 miss | +0.081 miss | -0.028 miss |
| Long | Blackout | 1 | Local | +0.097 pass | +0.013 miss | +0.089 miss | -0.020 miss |
| Long | Blackout | 2 | Guarded | +2.253 pass | +1.426 miss | +2.995 pass | +0.046 miss |
| Long | Blackout | 2 | Local | +12.120 pass | +11.293 miss | +12.862 pass | +9.913 pass |
| Short | Pulse | 1 | Guarded | +0.175 pass | -0.137 miss | +0.192 miss | -0.261 miss |
| Short | Pulse | 1 | Local | +0.452 pass | +0.140 miss | +0.469 miss | +0.016 miss |
| Short | Pulse | 2 | Guarded | +0.442 pass | -0.004 miss | +0.576 pass | -4.165 miss |
| Short | Pulse | 2 | Local | +11.879 pass | +11.434 miss | +12.014 pass | +7.272 miss |
| Short | Blackout | 1 | Guarded | +0.390 pass | +0.012 miss | +0.383 miss | -0.123 miss |
| Short | Blackout | 1 | Local | +0.375 pass | -0.003 miss | +0.367 miss | -0.138 miss |
| Short | Blackout | 2 | Guarded | +2.376 pass | +1.539 miss | +3.195 pass | +0.245 miss |
| Short | Blackout | 2 | Local | +11.857 pass | +11.020 miss | +12.676 pass | +9.726 pass |
| Double | Pulse | 1 | Guarded | +0.115 miss | +0.236 miss | +0.206 miss | +0.257 miss |
| Double | Pulse | 1 | Local | +0.318 pass | +0.439 pass | +0.409 miss | +0.460 pass |
| Double | Pulse | 2 | Guarded | -0.109 miss | +0.035 miss | -0.177 miss | -3.985 miss |
| Double | Pulse | 2 | Local | +12.751 pass | +12.895 pass | +12.683 pass | +8.875 pass |
| Double | Blackout | 1 | Guarded | -0.109 miss | +0.077 miss | -0.263 miss | +0.065 miss |
| Double | Blackout | 1 | Local | +0.211 miss | +0.396 pass | +0.057 miss | +0.385 pass |
| Double | Blackout | 2 | Guarded | +2.400 pass | +1.302 miss | +3.437 pass | -0.024 miss |
| Double | Blackout | 2 | Local | +12.190 pass | +11.092 pass | +13.227 pass | +9.766 pass |
| Single | Pulse | 1 | Guarded | +0.240 miss | +0.570 miss | +0.370 miss | +0.553 miss |
| Single | Pulse | 1 | Local | +0.736 miss | +1.066 pass | +0.865 miss | +1.049 pass |
| Single | Pulse | 2 | Guarded | -0.275 miss | +0.076 miss | -0.433 miss | -3.345 miss |
| Single | Pulse | 2 | Local | +11.784 pass | +12.136 pass | +11.627 pass | +8.715 pass |
| Single | Blackout | 1 | Guarded | -0.229 miss | +0.192 miss | -0.645 miss | +0.165 miss |
| Single | Blackout | 1 | Local | +0.554 miss | +0.975 pass | +0.138 miss | +0.949 pass |
| Single | Blackout | 2 | Guarded | +2.492 pass | +1.091 miss | +3.881 pass | -0.027 miss |
| Single | Blackout | 2 | Local | +11.285 pass | +9.884 pass | +12.674 pass | +8.766 pass |

## All schedules

Each row covers the same training seeds. Strict requires positive family gains, a positive lower crossed endpoint and outright wins on at least 80% of **all** seeds at both budgets. Promotion has additional absolute performance, margin, validation and transfer criteria. The validation rival was selected using one replay.

### Long jobs with Targeted

| Schedule | Guarded 1 | Guarded 2 | Local 1 | Local 2 | Validation rival | Strict | Promote |
|---|---:|---:|---:|---:|---|---|---|
| Pulse | +0.050 pass | +0.103 pass | +0.130 pass | +12.569 pass | Standard | no | no |
| Blackout | +0.089 pass | +2.253 pass | +0.097 pass | +12.120 pass | Standard | no | no |
| Duplex | +0.161 pass | +3.511 pass | +0.203 pass | +11.497 pass | Balanced | no | no |
| Rotary | +0.107 pass | +6.983 pass | +0.126 pass | +8.011 pass | Guarded | no | no |
| Ring | +0.087 pass | +1.842 miss | +0.067 pass | +1.862 miss | Balanced | no | no |
| Tile | +0.100 miss | +0.000 miss | +0.119 pass | +0.440 miss | Standard | no | no |
| Paired | +0.080 miss | +0.000 miss | +0.263 pass | +2.960 miss | Mean | no | no |
| Stress | +0.198 miss | -3.491 miss | +0.166 miss | -3.301 miss | Standard | no | no |
| Scan | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Fixture | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Open | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Burst | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Static | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Shuffled | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Cold | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Eclipse | +0.056 pass | +5.807 pass | +0.037 pass | +12.133 pass | Standard | no | no |
| Outage | +0.033 miss | +0.058 miss | +0.175 pass | +4.347 pass | Standard | no | no |

### Short jobs with Targeted

| Schedule | Guarded 1 | Guarded 2 | Local 1 | Local 2 | Validation rival | Strict | Promote |
|---|---:|---:|---:|---:|---|---|---|
| Pulse | +0.175 pass | +0.442 pass | +0.452 pass | +11.879 pass | Standard | no | no |
| Blackout | +0.390 pass | +2.376 pass | +0.375 pass | +11.857 pass | Standard | no | no |
| Duplex | +0.565 pass | +3.725 pass | +0.705 pass | +11.002 pass | Balanced | no | no |
| Rotary | +0.430 pass | +7.180 pass | +0.490 pass | +7.617 pass | Guarded | no | no |
| Ring | +0.387 pass | +1.753 miss | +0.274 pass | +1.773 miss | Balanced | no | no |
| Tile | +0.516 miss | +0.000 miss | +0.551 pass | +0.419 miss | Standard | no | no |
| Paired | +0.363 miss | +0.000 miss | +0.779 pass | +2.868 miss | Mean | no | no |
| Stress | +0.316 miss | -3.315 miss | +0.184 miss | -3.208 miss | Standard | no | no |
| Scan | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Fixture | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Open | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Burst | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Static | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Shuffled | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Cold | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Guarded | no | no |
| Eclipse | +0.230 pass | +5.850 pass | +0.118 pass | +11.960 pass | Standard | no | no |
| Outage | +0.124 miss | +0.258 miss | +0.422 pass | +4.458 pass | Standard | no | no |

### Double jobs with Standard

| Schedule | Guarded 1 | Guarded 2 | Local 1 | Local 2 | Validation rival | Strict | Promote |
|---|---:|---:|---:|---:|---|---|---|
| Pulse | +0.236 miss | +0.035 miss | +0.439 pass | +12.895 pass | Balanced | no | no |
| Blackout | +0.077 miss | +1.302 miss | +0.396 pass | +11.092 pass | Guarded | no | no |
| Duplex | +0.376 pass | +1.975 miss | +0.501 pass | +10.120 pass | Balanced | no | no |
| Rotary | +0.285 pass | +6.850 pass | +0.356 pass | +8.346 pass | Targeted | no | no |
| Ring | +0.169 pass | +1.706 miss | +0.236 pass | +1.824 miss | Balanced | no | no |
| Tile | +0.157 pass | +0.000 miss | +0.438 pass | +0.431 miss | Balanced | no | no |
| Paired | +0.217 miss | +0.000 miss | +0.941 pass | +2.893 miss | Mean | no | no |
| Stress | +0.160 miss | -0.476 miss | +0.184 miss | -0.230 miss | Targeted | no | no |
| Scan | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Fixture | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Open | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Burst | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Static | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Shuffled | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Cold | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Eclipse | +0.199 pass | +3.501 pass | +0.239 pass | +9.913 pass | Balanced | no | no |
| Outage | +0.101 miss | +0.106 miss | +0.728 pass | +4.656 pass | Balanced | no | no |

### Single jobs with Standard

| Schedule | Guarded 1 | Guarded 2 | Local 1 | Local 2 | Validation rival | Strict | Promote |
|---|---:|---:|---:|---:|---|---|---|
| Pulse | +0.570 miss | +0.076 miss | +1.066 pass | +12.136 pass | Balanced | no | no |
| Blackout | +0.192 miss | +1.091 miss | +0.975 pass | +9.884 pass | Guarded | no | no |
| Duplex | +0.831 pass | +1.737 miss | +1.134 pass | +9.230 pass | Balanced | no | no |
| Rotary | +0.654 pass | +5.864 pass | +0.827 pass | +7.677 pass | Targeted | no | no |
| Ring | +0.383 miss | +1.353 miss | +0.556 pass | +1.600 miss | Balanced | no | no |
| Tile | +0.369 pass | +0.000 miss | +1.073 pass | +0.378 miss | Balanced | no | no |
| Paired | +0.462 miss | +0.000 miss | +1.980 pass | +2.550 miss | Mean | no | no |
| Stress | +0.275 miss | -0.272 miss | +0.341 miss | -0.004 miss | Targeted | no | no |
| Scan | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Fixture | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Open | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Burst | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Static | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Shuffled | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Cold | +0.000 miss | +0.000 miss | +0.000 miss | +0.000 miss | Targeted | no | no |
| Eclipse | +0.446 pass | +3.211 pass | +0.557 pass | +9.152 pass | Balanced | no | no |
| Outage | +0.238 miss | +0.226 miss | +1.559 pass | +4.745 pass | Balanced | no | no |

## Reading the tables

* CSV scores and gains are fractions. A gain of 0.001 means 0.1 percentage points. The comparison table reports every registered contrast, with layout-only, seed-only and crossed pointwise intervals. The three intervals reuse the same paired draws. There is no correction for multiple comparisons.
* Only the long and short inspected and double and single original suites enter these gates. Other families are transfer diagnostics. The four families in each suite have equal weight. The 24 distinct exported controllers are scored once and weighted by the exact seed assignments.
* The curves include budgets four and eight. Costs are charged answer calls, distinct inputs and ticks per seed including setup. The equal-tick subset is descriptive. Conditioning on this post-selection quantity can introduce bias. One replay still buys exactly two answers per arm.
* Counts of seed and pair combinations describe the finite run. Never treat their product as the independent sample size. A win on a seed can contain individual pairs won by the other buyer. The family table keeps both complete and terminal scores to expose early errors.
