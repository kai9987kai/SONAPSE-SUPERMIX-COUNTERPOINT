# V10 · How sensitive are the gains to the wiring?

The [registered test](../PROTOCOL-v10.md) samples a public port order and a private mount per seed. The same wiring can recur. This **post-run diagnostic** asks what would happen with a different mixture of those wirings. All of the calculations below reuse the frozen decision rules and existing held-out table scores. They do not add new independent examples or alter any pass decision.

## Replacing the mount lottery with all four possibilities

On each reliable drawing there are four supported assignments. The planner already specifies the controller it will deploy under each possible truth, after each replay. Local determines a comparable map. We can therefore inspect all four alternatives while keeping the seed's public port order, available questions and tie breaking fixed.

The [checker](../tools/balance_mounts.py) derives each plan independently of the installed mount, then compiles the hypothetical programs in each truth's coordinates. All 576 combinations of the 24 leading truth and deployment programs match previously scored table bytes. The branch for the installed device must recover both archived program IDs. We check every such match and require all exact Local successes to survive even on the other three branches. No new device answers are purchased.

The [data](v10/mounts.csv) cover seven trustworthy conditions. Each has 4,096 public menus, 16,384 branches, 24 possible public orders and 96 distinct order–mount combinations. The number of sampled seeds in the 96 combinations ranges from 27 to 60 on the two required schedules. A menu here is a seeded instance. Instances can yield identical questions. Columns for each suite report clean-pair gains, wins, ties and losses among the branches, changes in exact recovery, practice forecasts and sign reversals.

## Changes in clean-pair accuracy over Local

All numbers are percentage points. The registered column uses the installed assignment. The next column averages the four possible assignments per menu. The third weights all 96 order–mount combinations equally. The last gives the smallest and largest all-mount estimates when leaving out one of the 24 true command mappings. These ranges are deterministic sensitivity checks and have no confidence level.

| Suite | Schedule | Replays | Registered | All four mounts | Equal weight per combination | Omit one mapping |
|---|---|---:|---:|---:|---:|---:|
| Two jobs | Pulse | 1 | +0.431 | +0.425 | +0.432 | +0.305 to +0.472 |
| Two jobs | Pulse | 2 | +8.669 | +8.438 | +8.748 | +4.680 to +8.826 |
| Two jobs | Blackout | 1 | +0.399 | +0.399 | +0.410 | +0.283 to +0.417 |
| Two jobs | Blackout | 2 | +10.321 | +10.085 | +10.337 | +6.318 to +10.549 |
| Fresh V9 | Pulse | 1 | +1.023 | +1.008 | +1.029 | +0.698 to +1.134 |
| Fresh V9 | Pulse | 2 | +8.571 | +8.399 | +8.675 | +5.141 to +8.786 |
| Fresh V9 | Blackout | 1 | +0.991 | +0.991 | +1.018 | +0.704 to +1.037 |
| Fresh V9 | Blackout | 2 | +9.263 | +9.048 | +9.266 | +5.729 to +9.464 |

For each suite, panel and budget, the row labelled `all` gives the all-mount estimate. For the equal combination estimate take the simple mean of the other 96 gains. For the final column, exclude each value of `truth` in turn and average the remaining gains weighted by `branches`. The [viewer](../demo/balance.html) also lets you give equal weight to each of the 24 true wirings among the **installed** devices only. The two reweightings answer different questions.

## Which devices lose?

The mean advantage persists under each of these reweightings. It does not imply an advantage on every device. On two-job Pulse at one replay, 28 of the 96 combinations improved on average, 64 tied and four declined. Across all 16,384 branches there were 2,451 wins, 13,555 ties and 378 losses. Among the installed devices, all 90 losing seeds had the straight-through wiring. That group had 159 seeds, 69 ties, zero wins and a mean loss of 0.670 percentage points. See [the 24 observed groups](v10/bindings.csv).

[Pulse seed 90054](../demo/live.html?archive=parcel-90054-1-loss#v10=90054,1,local,pulse) illustrates a tradeoff the planner could anticipate. The four possible devices had first-replay practice changes of 0, +2,139, −488 and +69 pairs out of 16,384. The policy allowed a loss because two other assignments improved and all exact successes were protected. The declining assignment happened to be installed. It lost 1.184 points across the two-job suite. Both planners recovered it exactly at two replays.

For both Pulse and Blackout at two replays there were zero losing branches on either suite, including the hypothetical mounts. First-replay practice forecasts can still misestimate the impact. For Pulse on two jobs the average practice change was +1.135 points, compared with +0.425 observed over all mounts. These conclusions depend on the task generator, available measurement windows, correct drawing and shared predictor. Stress deliberately breaks the drawing contract and is excluded from this conditional calculation. Its measured results remain in [the main report](v10/results.md).

Rebuild the data with `python -B -m tools.balance_mounts --run runs/v10 --out build/v10-mounts.csv` from the project root.

## Do the same seeds win twice?

A pass at each budget can come from different devices. The [overlap check](../tools/balance_overlap.py) joins the signed score differences by seed before counting. A win means more clean pairs than Local for that seed on the entire four-family suite. On Pulse and Blackout each seed kept its win, tie or loss status when switching between the two suites. The sizes of the differences changed. That agreement does not hold on every other panel.

| Schedule | Won at both budgets | Won only at 1, tied at 2 | Tied at 1, won at 2 | Tied at both | Lost at 1, tied at 2 |
|---|---:|---:|---:|---:|---:|
| Pulse | 395 | 234 | 778 | 2,599 | 90 |
| Blackout | 431 | 164 | 123 | 3,378 | 0 |

Across the two schedules, both budgets and both suites, **82 of 4,096 seeds won all eight**. Another 1,427 won at least once with ties on the remaining comparisons. Exactly 2,497 tied throughout. The remaining 90 lost at one replay on Pulse in both suites and tied on the other six comparisons. The [viewer guide](v10-viewer.md) explains how to inspect and export the seeds in each group.

The [full counts](v10/overlap.json) use W for a win, T for a tie and L for a loss, with the order specified in the file. All 15 panels are included. The programs share the same underlying device across the two suites. The sets of winning seeds cannot be treated as independent replications.

## Does input length account for the improvement?

Each policy paid for 74 terminal answers at one replay and 76 at two on these schedules. Their questions can have different lengths. The [cost records](v10/curve.csv) include all setup ticks. The largest difference in the mean between Targeted and Local across these four comparisons was 0.311 ticks in absolute value.

| Schedule | Replays | Targeted mean ticks | Local mean ticks | Equal-length seeds | Gain on those seeds, two jobs | Gain on those seeds, fresh V9 |
|---|---:|---:|---:|---:|---:|---:|
| Pulse | 1 | 251.412 | 251.723 | 2,782 | +0.184 pp | +0.422 pp |
| Pulse | 2 | 262.552 | 262.378 | 2,129 | +4.377 pp | +4.320 pp |
| Blackout | 1 | 251.443 | 251.451 | 3,064 | +0.144 pp | +0.362 pp |
| Blackout | 2 | 259.918 | 259.973 | 2,914 | +4.338 pp | +3.840 pp |

Mean gains were positive in both suites at both budgets whether Targeted used shorter, equal or longer inputs than Local. Group membership depends on which questions each policy chose. This is a descriptive comparison. It cannot isolate the causal effect of sequence length or account for the cost of simulating the candidate programs. None of these post-run checks enters the registered test.

Rebuild with `python -B -m tools.balance_overlap --run runs/v10 --out build/v10-overlap.json`. The checker reads the sealed contrasts in seed order, verifies every input file it consumes and confirms the two answer budgets against all 4,096 cost records.
