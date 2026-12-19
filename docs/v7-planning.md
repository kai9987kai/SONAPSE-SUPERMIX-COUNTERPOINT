# Why plan around a scheduled reading?

An operator can request a measurement now. The next slot will only read an armed flag for a particular port. A greedy question about that same flag can split the leading candidates in half right now, yet leave the operator with the same split twice. Buying a less balanced question about a different property can separate more devices by the end of the unit.

The schedule is part of the experiment. Both buyers see it. Both pay for one real terminal reply in each slot and must exclude their own earlier purchases. A flag window usually contains nine possible setups. Those questions can discriminate among lower-weight programs even when they all have the same partition of the leaders. The [protocol](../PROTOCOL-v7.md) includes three unrestricted comparisons to measure how much depends on the schedule.

## The prediction rule

The [V5 program library](../pinpoint/replay.py) and [V6 stable setup](../horizon/replay.py) leave 840 distinct programs before any device measurements. A program assigns an update rule to each of nine commands. Retain it exactly when its predictions agree with the transcript. The first surviving program of greatest weight supplies every controller transition. A mechanism for selecting a question can simulate candidate replies without consulting the device. Only the actual purchased answer can update the real transcript.

All 24 highest-weight programs tie. Each is correct on all histories for exactly one permutation of ARM, CANCEL, SWAP and IDLE. A screen may reduce that set. In Scan the four register readings identify the swap, leaving six leading assignments of the other three ports. The lower-weight programs are still present in the predictor, the secondary Gini calculation and the recorded counts.

## Protecting individual deployments

At each of two checkpoints simulate what Peak would deploy if each remaining leading program were the truth. This uses the public menu, program predictions and seeded ordering. The learner cannot see another policy's transcript.

A proposed leaf contains some subset of those programs. Let its earliest survivor be F. For the hypothetical device F the deployed prediction is exact. For every other device in the leaf require that simulated Peak would also deploy F at this checkpoint. The plan is invalid if even one such device would get a different wrong controller. Because Peak itself is feasible, this rule always leaves an option. It also protects a partly successful wrong prediction whose replacement could fail on different histories.

The [planner](../prism/replay.py) searches adaptive trees through answer four. For each legal split sum the best descendant values on all nonempty branches. Each leaf at answer two or four contributes one recovered leader at that checkpoint. Compare totals lexicographically, maximizing one-replay recovery first. Break remaining ties by Peak's two Gini scores and seeded order. Identical partitions can share values. A previously bought question has become constant and cannot improve any future split. Repeated partitions have alternative coordinates in the registered windows. A singleton cannot lose its true leader. All buyers still pay for all scheduled answers.

Thus, **if the true device is among the initial leaders** and is deterministic, at each focal budget Targeted must either match Peak's deployment or be exactly correct. This implies no lost clean pairs relative to Peak on those devices, even on unseen inputs. There is no such guarantee for other controls, other device families, noisy observations or later checkpoints. The [independent audit](v7-audit.md) checks this condition against actual model bytes and the reachable joint state graph.

## How much headroom was there?

This separate calculation gives all 24 possible devices the same weight under each of 2,048 public menu seeds. Each entry counts exact controllers out of 49,152 opportunities per panel. The pairs of numbers correspond to one and two replays. These are analytic limits for exact identification, distinct from sampled clean-pair accuracy.

| Menu | Peak | Best with protection | Best without protection |
|---|---:|---:|---:|
| Scan | 19,314 / 38,114 | 27,516 / 45,056 | 28,672 / 45,056 |
| Fixture | 16,384 / 33,470 | 28,672 / 45,056 | 28,672 / 45,056 |
| Open | 20,886 / 41,353 | 24,682 / 47,117 | 28,672 / 47,104 |
| Burst | 21,543 / 37,241 | 23,197 / 40,688 | 24,635 / 43,396 |
| Static | 32,768 / 49,152 | 32,768 / 49,152 | 32,768 / 49,152 |
| Shuffled | 29,422 / 48,032 | 29,422 / 48,032 | 29,422 / 48,032 |
| Cold | 8,192 / 32,768 | 8,192 / 32,768 | 8,192 / 32,768 |

The [second solver](../tools/prism_bounds.py) builds the predictor independently, checks all 576 leader–device matches and enumerates the possible partitions of each screen. It groups the two answers in each unit, then combines feasible second-unit trees. A protected leaf must be a singleton or a subset of a Peak leaf preserving that leaf's first leader. Both optima prioritize the first checkpoint. The unprotected solver can give up second-checkpoint recoveries to win more at one, as in Open. Its second count is conditional on achieving its first count. Myopic optimizes only the current unit.

In Fixture every schedule has a strict protected improvement in both counts. The number of schedules with headroom is different from the number of sampled devices that improve. On the three unrestricted panels, no schedule improves over Peak's exact-identification counts while preserving its correct predictions. See the [counts and distributions](v7/bounds.json) and [tests of all 24 assignments on a development menu](../tests/test_prism_bounds.py).

Run `python -B -m tools.prism_bounds` from the project root. This analysis uses the registered seed list and no held-out histories, recorded answers or fitted controllers. It does not alter any gate.
