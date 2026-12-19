# V9 · Better averages, incomplete consistency against Local

**Targeted beat Local on mean clean-pair accuracy at both budgets on all seven reliable drawing conditions. No condition passed the registered test at both budgets.** The four individual passes were Paired at one replay and Pulse, Duplex and Rotary at two. Neither the required replication nor universal improvement, the strict criterion or promotion passed. The registered V9 policy stays optional.

## Matched results

Both policies have the same public information, 840-program predictor, weights, tie rule for deployment and 476-byte controller format. They each get 72 trusted answers on these panels plus exactly two answers per replay. Local optimizes exact recovery for the next replay. [Targeted](docs/v9-planning.md) plans through two replays and may change a wrong controller to preserve more of the guarded edit mechanism. It cannot change how the predictor deploys the surviving programs. Planning time and event counts can differ.

A pair is clean only when every action of both histories is correct. Rates average the four new families equally. Differences and pointwise crossed 95% intervals are in percentage points, computed before rounding. Wins, ties and losses compare the mean clean-pair rate within each of the 3,072 matched seeds.

| Condition | Replays | Targeted | Local | Gain | Crossed 95% | Wins / ties / losses | Consistency |
|---|---:|---:|---:|---:|---:|---:|---|
| Pulse | 1 | 47.06% | 46.57% | +0.49 | +0.40 to +0.57 | 408 / 2,633 / 31 | Fail |
| Pulse | 2 | 80.35% | 68.21% | +12.14 | +11.17 to +13.13 | 930 / 2,142 / 0 | Pass |
| Blackout | 1 | 57.61% | 56.83% | +0.79 | +0.70 to +0.87 | 386 / 2,664 / 22 | Fail |
| Blackout | 2 | 70.80% | 61.97% | +8.83 | +7.94 to +9.70 | 428 / 2,440 / 204 | Fail |
| Duplex | 1 | 54.17% | 53.86% | +0.31 | +0.26 to +0.36 | 233 / 2,839 / 0 | Fail |
| Duplex | 2 | 90.64% | 82.93% | +7.71 | +6.90 to +8.51 | 551 / 2,497 / 24 | Pass |
| Rotary | 1 | 46.25% | 46.07% | +0.18 | +0.14 to +0.23 | 172 / 2,801 / 99 | Fail |
| Rotary | 2 | 83.08% | 81.43% | +1.65 | +1.35 to +1.97 | 648 / 2,424 / 0 | Pass |
| Ring | 1 | 57.47% | 57.28% | +0.19 | +0.15 to +0.24 | 131 / 2,867 / 74 | Fail |
| Ring | 2 | 98.40% | 98.12% | +0.28 | +0.21 to +0.35 | 68 / 3,004 / 0 | Fail |
| Tile | 1 | 57.57% | 56.83% | +0.74 | +0.65 to +0.83 | 437 / 2,635 / 0 | Fail |
| Tile | 2 | 100.00% | 99.59% | +0.41 | +0.22 to +0.63 | 15 / 3,057 / 0 | Fail |
| Paired | 1 | 58.52% | 56.96% | +1.57 | +1.42 to +1.73 | 588 / 2,458 / 26 | Pass |
| Paired | 2 | 100.00% | 97.25% | +2.75 | +2.22 to +3.29 | 99 / 2,973 / 0 | Fail |
| Stress | 1 | 30.58% | 30.71% | -0.13 | -0.47 to +0.20 | 196 / 2,739 / 137 | Fail |
| Stress | 2 | 70.67% | 70.06% | +0.61 | -0.16 to +1.45 | 159 / 2,769 / 144 | Fail |

The other seven panels had no diagram. Both policies delegated to the existing Myopic method and tied on all seeds. Under a misleading diagram the Stress intervals include zero. [All 300 comparisons](docs/v9/comparisons.csv), [all family rates](docs/v9/curve.csv), [seed outcomes](docs/v9/local.csv) and [wiring breakdowns](docs/v9/bindings.csv) include four and eight replays as well.

## Why a positive mean was insufficient

The [registered requirements](PROTOCOL-v9.md) include positive gains in **each** new family and a positive lower crossed bound. At least 308 seeds must differ, at least 80% of differences must be wins, the one-sided exact win lower bound must exceed 50% and the overall loss upper bound must stay at or below 5%.

| Primary test | Curtain | Hinge | Fuse | Phantom | What determined the decision |
|---|---:|---:|---:|---:|---|
| Pulse, 1 | −0.74 | +2.64 | +1.39 | −1.33 | Two families declined |
| Blackout, 1 | −0.16 | +1.78 | +1.58 | −0.06 | Two families declined |
| Pulse, 2 | +11.39 | +13.18 | +15.51 | +8.48 | 930 wins, zero losing seeds |
| Blackout, 2 | +8.21 | +10.18 | +11.01 | +5.93 | 428 of 632 differences favored Targeted. The loss upper bound was 7.43% |

Tile and Paired reached 100% at two replays. Local was already so accurate that only 15 and 99 seeds, respectively, improved. Neither reached the minimum number of differences. Most devices tied. The [decision file](runs/v9/decision.json) has the individual gate calculations.

## Exact recovery and behavior

* At one replay every reliable condition had identical exact success sets. Local already maximizes the number of exact recoveries per public order. The mean improvement came entirely from changes between imperfect controllers. [The enumeration](docs/v9/bounds.json) covers every order.
* At two replays the reliable conditions produced 1,103 exact repairs against Local and no exact losses. Pulse had 393 repairs and 537 other winning seeds. Blackout had 308 repairs and 120 other winning seeds. All 204 of its losses came from changes between imperfect controllers. Stress lost 21 exact recoveries at one replay and 107 at two.
* Even with zero losing seeds, Pulse at two replays gained 12,135,875 seed-pair outcomes and lost 1,442,939. These counts reuse devices and histories. On the 26 earlier families the mean gain was 11.43 points, with a loss of 11.64 on Transfer. At one replay those earlier families averaged −0.13 points on Pulse. Blackout averaged +0.63 and +9.27 on the earlier families. The [behavior report](runs/v9-behavior.json) also separates edits and cancellations.
* A [supplemental comparison against V8 Targeted](docs/v9/legacy.csv) found one-replay gains of 15.95, 14.98 and 12.36 points on Ring, Tile and Paired. At two replays Ring fell 1.60 points from V8's 100%, Tile tied and Paired rose 0.72 points. Stress fell 0.36 at one and rose 0.17 at two. All eleven shared panels retained V8's deployments at four and eight replays. The original V8 Local transcripts and programs matched exactly on all four drawing panels. The other seven panels use the V8 implementation directly.

## Inspect the tradeoff

* [Pulse win](demo/live.html?archive=curtain-70023-1-win#v9=70023,1,local,pulse) on seed 70023. Targeted retained 260 candidates versus Local's 240. Both controllers were imperfect. Only Local failed this pair, at step 126. [Question ledger](examples/v9/pulse-win/questions.csv)
* [Pulse loss](demo/live.html?archive=curtain-70160-1-loss#v9=70160,1,local,pulse) on seed 70160. The first question matched, and the second differed. Both ended with 260 candidates. Targeted failed at step 45. [Question ledger](examples/v9/pulse-loss/questions.csv)
* Compare a [Blackout exact repair](demo/live.html?archive=curtain-70023-2-win#v9=70023,2,local,blackout) with a [Blackout loss](demo/live.html?archive=curtain-70010-2-loss#v9=70010,2,local,blackout), a [Paired win](demo/live.html?archive=curtain-70001-1-win#v9=70001,1,local,paired) and a [misleading diagram](demo/live.html?archive=curtain-70013-2-loss#v9=70013,2,local,stress). These are selected examples. The full [viewer](demo/delta.html) shows both directions and the distribution.

For applications requiring preservation of **every** previously clean history, use the separate [exact-or-identical planner](docs/v9-exact.md) on verified devices. All 506 ordered changes between distinct imperfect leaders have short counterexamples. With this predictor, a universal no-loss requirement therefore forces one-replay ties with Local. The conservative planner preserved all 5,376 first deployments in a separate device grid and repaired 62 second deployments without any other change. This post-registration result does not alter V9's decision.

## Evidence boundaries

The [freeze](configs/freeze-v9.json) preceded validation and locked data acquisition. All 3,072 new seeds ran on every panel. There were 7,168 unseen pairs per family, 215,040 pairs in 30 families and 46,223,282 scored events per program. The [four new families](docs/v9-cohort.md) increase edit density and hide the required distinction until the final action. Some single-operation cases can be easier. These are synthetic devices with trusted setup, fixed grammar and noiseless answers. Clean-pair scores do not establish general learning or robustness to incorrect diagrams.

The [sealed run](runs/v9/receipt.json) binds all 12,306 entries. [Reproduction](REPRODUCE.md) covers the original replay, the [independent audit](docs/v9-audit.md), native checks, the browser and supplemental analyses. See the [ledger](LEDGER.md) for verification results.
