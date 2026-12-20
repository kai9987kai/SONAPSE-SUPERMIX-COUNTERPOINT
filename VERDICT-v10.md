# V10 · Targeted passes the Local consistency test at both budgets

**Pass on the registered comparison.** At one replay, better questions improved behavior even when neither method recovered the exact controller. The average gain was small. With two replays, Targeted could also identify the correct controller on hundreds of additional seeds. Most seeds still tied.

[Open both tests](demo/balance.html) · [All 15 conditions](docs/v10/results.md) · [Pre-registered rules](PROTOCOL-v10.md) · [Reproduce](REPRODUCE.md)

## What passed?

The score is the fraction of pairs on which **every action on both histories** was correct. Each row below uses the same 4,096 seeds and the same 32,768 pairs within its suite. The gains and interval endpoints are in percentage points, computed before rounding. A seed wins if its clean-pair count is higher than Local's.

| Suite | Condition | Replays | Targeted | Local | Gain | Crossed 95% | Wins / ties / losses |
|---|---|---:|---:|---:|---:|---:|---:|
| Two jobs | Pulse | 1 | 39.350% | 38.919% | +0.431 | +0.385 to +0.478 | 629 / 3,377 / 90 |
| Two jobs | Pulse | 2 | 73.513% | 64.844% | +8.669 | +7.846 to +9.481 | 1,173 / 2,923 / 0 |
| Two jobs | Blackout | 1 | 51.940% | 51.541% | +0.399 | +0.357 to +0.444 | 595 / 3,501 / 0 |
| Two jobs | Blackout | 2 | 66.637% | 56.317% | +10.321 | +9.488 to +11.222 | 554 / 3,542 / 0 |
| Fresh V9 | Pulse | 1 | 47.034% | 46.010% | +1.023 | +0.926 to +1.128 | 629 / 3,377 / 90 |
| Fresh V9 | Pulse | 2 | 77.892% | 69.322% | +8.571 | +7.835 to +9.290 | 1,173 / 2,923 / 0 |
| Fresh V9 | Blackout | 1 | 58.167% | 57.176% | +0.991 | +0.905 to +1.087 | 595 / 3,501 / 0 |
| Fresh V9 | Blackout | 2 | 71.118% | 61.855% | +9.263 | +8.518 to +10.066 | 554 / 3,542 / 0 |

**All eight checks passed separately.** The [V9 rule](PROTOCOL-v9.md) requires improvement in every scored family, a positive lower crossed bound, at least 410 changed seeds, at least 80% wins among those, a one-sided 95% lower win bound above 50% and a 95% upper loss bound of at most 5% over all seeds. The narrowest individual family gain in these eight tests was +0.194 points. Pulse at one replay won 87.48% of the changed seeds, with an 85.27% lower bound and a 2.61% overall upper loss bound. The other three comparisons in each suite won every changed seed. See [all gates](docs/v10/consistency.csv).

**How often did the same device win?** In each suite 395 Pulse seeds and 431 Blackout seeds beat Local at both budgets. Across all eight comparisons, 82 seeds won every time, 2,497 tied every time and 90 lost at least once. Mean gains also stayed positive on seeds where both methods used equal input lengths. See the [paired breakdown and its limits](docs/v10-sensitivity.md#do-the-same-seeds-win-twice).

**Fail on strict success and promotion.** Strict success requires at least 3,277 outright wins in every required comparison. At most 1,173 seeds won. One-replay promotion requires at least 90% accuracy, a ten-point gain and retention and uncertainty criteria against Local, Random and the validation winner. Even the best one-replay result here reached only 58.17%.

The 2,000 crossed bootstrap draws resample both seeds and pairs within each family. Intervals are pointwise. Conditions share histories, training seeds and sometimes the same physical device. The two suites use different histories and the same learned tables. These are dependent checks. Counting every seed-by-pair result as an independent data point would overstate precision.

## Why was this harder?

The [registered run](runs/v10/receipt.json) increased from 3,072 to **4,096 fresh seeds** (90001–94096) and from 215,040 to **278,528 unseen pairs**. All 30 previous families received new samples, with 8,192 pairs per family. The four new families add 32,768 pairs with two jobs per history. They cross two sets of 32 edit conditions and four predecessor families twice. A real RESET separates the jobs. Each history spans 241–255 ticks. The [input audit](runs/v10/locked-audit.json) records 98,304 distinct component jobs and 69,129,952 task ticks across the 34 families.

As a check on difficulty, the [single-job scorer](tools/balance_jobs.py) evaluated each part of these same new inputs in isolation. Adding the first job removed the following percentage points of clean-pair accuracy from the exact same final jobs.

| Condition | Targeted at 1 | Local at 1 | Targeted at 2 | Local at 2 |
|---|---:|---:|---:|---:|
| Pulse | 7.65 | 7.11 | 4.30 | 4.52 |
| Blackout | 6.20 | 5.63 | 4.49 | 5.53 |

All 786,432 two-job records across 24 distinct programs were recovered exactly by combining the two separate runs. [Results by arm](docs/v10/jobs.csv) include the number of failures in each component. This is a descriptive check of the added work. The [fresh V9 replication](demo/balance.html?suite=replication) uses its own samples.

## What changed in Targeted?

Pulse restricts the second purchase in each early replay to an armed-state test. Blackout allows unrestricted testing at first, then only register reads on the next replay. Both planners know the public connector diagram. Local plans the next two terminal questions for exact recovery. [V10 Targeted](docs/v10-planning.md) explores adaptive plans over four questions and compares the resulting controllers on 16,384 unlabelled practice pairs. It uses the weakest of four workload gains as well as the mean. Each possible wiring provides hypothetical answers. The actual wiring stays hidden.

The chosen plan must keep every exact Local result at both checkpoints on each supported wiring. At two replays a changed prediction must also clear a per-device practice margin. A first-replay call buys just the first two answers on its own path. Both selectors use the same 840-hypothesis predictor, the same 72 setup answers on these panels and the same deployment rule. They pay 74 or 76 answers in total. Deployment remains a 476-byte CPT1 table. The added offline simulation is an extra cost. [Mean input lengths](docs/v10/curve.csv) also differ slightly.

* At one replay both methods recovered 1,514 exact programs on Pulse and 2,048 on Blackout. **Every gain came from different imperfect programs.** Local already attains the [exact-count ceiling](docs/v10-planning.md) on a valid drawing.
* At two replays Targeted preserved Local's 2,601 exact Pulse successes and added 339. The other 834 winning seeds still had two imperfect programs. Blackout kept all 2,240 exact Local successes and added 431. The remaining 123 wins were partial improvements. At four and eight replays the two methods tied on the primary score.
* A seed win can contain lost pairs. On two-job Pulse at two replays, Targeted alone succeeded 12,377,664 times and Local alone succeeded 742,518 times across 134,217,728 matched seed-pair outcomes. The [behavior breakdown](runs/v10-behavior.json) counts these separately from seed losses.

## Would V9 have passed the same test?

**Guarded passed 3 of the 8 checks against Local. V10 passed all 8.** This is a post-run diagnostic on the same 4,096 seeds and the exact same histories. The [comparison tool](tools/balance_previous.py) applied the frozen rule and the same 2,000-draw paired bootstrap to the two existing controls. Every difference also matches the difference between the two registered Targeted contrasts at the individual seed and family levels. See [the full comparison](docs/v10/guarded.csv).

| Guarded vs Local | Two jobs | Fresh V9 | What changed with V10? |
|---|---|---|---|
| Pulse at 1 | Miss · +0.167 pp | Miss · +0.463 pp | Guarded lost on Parcel, Blank, Curtain and Phantom. V10 gained in all four as well as the other four families. |
| Pulse at 2 | Pass · +12.280 pp | Pass · +11.598 pp | Both policies had zero losing seeds. Guarded retained the larger mean gains. |
| Blackout at 1 | Pass · +0.328 pp | Miss · +0.839 pp | Guarded lost 0.152 points on Curtain. V10 gained 0.254 there. |
| Blackout at 2 | Miss · +10.341 pp | Miss · +9.308 pp | Guarded won 594 seeds but lost 277. V10 won 554 and lost none. |

This tradeoff matters. For example, Guarded won 92.79% of changed Pulse seeds at one replay, compared with 87.48% for V10. Higher consistency across tasks can still cost individual seeds. At two replays on Blackout, Guarded won only 68.20% of changed seeds. Its upper loss bound of 7.44% also exceeded the 5% limit.

## Where did Targeted lose?

**Fail on universal consistency.** Duplex and Rotary passed at both budgets on both suites. Ring changed too few seeds at both budgets. Tile and Paired changed too few at two, even though Targeted reached 100% on both. On all seven conditions without a drawing the planners revert to the same Myopic method and tie.

**Fail on unreliable diagrams.** On Stress the two-job gain at two replays was −0.242 points, with a crossed 95% interval of −1.239 to +0.793. The mean direction is inconclusive. There were 247 losses of exact Local recoveries. [See an example](demo/live.html?archive=parcel-90003-2-loss#v10=90003,2,local,stress). The supported-device protection depends on the real connector matching the public drawing.

**Tradeoff against Guarded.** On the two-job suite Targeted led V9 Targeted, now labelled Guarded, by 0.264 points on Pulse and 0.071 on Blackout at one replay. At two replays Guarded led by 3.611 and 0.020 points respectively. Guarded also led on Duplex by 2.019 points at two. Targeted led on Rotary by 7.355. Guarded won the one-replay validation comparison among the controls on all seven reliable layouts. It remains available. See [the control comparisons](docs/v10/comparisons.csv).

**Losses on other tasks.** The 26 diagnostic families include cases with very different requirements. On Pulse at two replays, Transfer dropped from Local's 94.68% to 81.00%, a 13.68-point loss. Chain fell by 2.51 points. Even within the new families some edit patterns lost. The [family curves](docs/v10/curve.csv) and [edit breakdown](runs/v10-behavior.json) preserve these reversals.

**Sensitivity to the wiring.** The post-run [mount analysis](docs/v10-sensitivity.md) checks all four possible mountings per public menu against the archived controller scores. No exact Local successes were lost on valid mounts. Giving each mount equal weight left all eight mean gains positive. On the actual one-replay Pulse test all 90 losing seeds came from one of the 24 true assignments. The other 69 seeds with that wiring tied. A deployment population dominated by that assignment could reverse the overall result.

## Replay the difference

* [Pulse 90007, one replay](demo/live.html?archive=parcel-90007-1-win#v10=90007,1,local,pulse) shows a win on Parcel at tick 248. Both controllers remain imperfect. Local had eliminated more hypotheses, leaving 240 to Targeted's 360. Its selected controller failed this pair. [The second replay](demo/live.html?archive=parcel-90007-2-win#v10=90007,2,local,pulse) recovered the exact controller for Targeted.
* [Pulse 90054, one replay](demo/live.html?archive=parcel-90054-1-loss#v10=90054,1,local,pulse) shows the cost at tick 122. The planner accepted a predicted loss for one of four possible devices in exchange for improvements on two. That losing device happened to be installed. Local alone solved this pair.
* [Pulse 90035](examples/v10/README.md) beat Local on the two-job suite and lost to it on Transfer. Guarded recovered the exact device. The two examples show how the conclusion can change with the task or comparator.
* [Ten exported examples](examples/v10/README.md) include the public port order, labels, eligible question counts, input coordinates, both histories, controller bytes and first disagreement. [The viewer](docs/v10-viewer.md) also lets you inspect negative outcomes, compare Guarded and export visible seeds.

## Verification

The [production replay](runs/v10/receipt.json) and [independent audit](docs/v10-audit.md) recovered the charged questions, controller bytes and registered decisions. The audit covered 6,881,280 paid device questions and 1,720,320 controller assignments. The [ARM64](runs/v10-arm64.json) and [emulated x64](runs/v10-x64.json) C99 builds each checked all 24 distinct programs on both input representations. Every state, output and case record agreed. Browser checks covered 58,490,880 exported rows, both suites and 16 linked examples.

[Measured planning cost](docs/v10-planning.md#planning-cost) was higher for Targeted than Local. The first Targeted fit took 4.34 seconds on this laptop and warm medians ranged from 1.91 to 2.93 ms. The [optional reader](READ-PLANS.md) can prepare the possible questions before connecting a device. On development fixtures it reproduced the same controllers on every supported branch. This utility was added after the experiment and has no role in the reported gains.

## Scope and use

Use `targeted_replay.fit(..., trusted_layout=True, balanced=True)` for a certified matching connector and schedule. Explicitly request `arms=["targeted"]` to acquire only that arm. [The API example](docs/v10-planning.md) uses a development fixture. V7, V8, Guarded and [the exact-only option](docs/v9-exact.md) retain their existing behavior. The [Live lab](demo/live.html) keeps its previous default and continuous exploration.

This is a finite synthetic result with known task structure. No evidence here establishes a general advantage of replay, equal offline compute, or transfer to unrelated hardware. The next experiment would need an independent workload and a fresh registration. A valuable test would make transfer retention and head-to-head performance against Guarded explicit requirements.
