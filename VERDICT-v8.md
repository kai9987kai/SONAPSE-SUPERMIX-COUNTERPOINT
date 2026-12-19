# V8 · Does Targeted consistently beat Myopic?

**Yes on three layouts with reliable connector diagrams, at both one and two replays. No on the original seven conditions.** All methods use the same predictor and buy two answers per replay. The improvement depends on using structure in the public diagram to choose questions. Local uses the same structure and substantially outscored Targeted at one replay. At two, Targeted led on all three layouts.

[Explore all 11 conditions](demo/apex.html) · [Watch a one-replay win](demo/live.html?archive=crossing-60001-1-win#v8=60001,1,myopic,ring) · [Watch a failed assumption](demo/live.html?archive=crossing-60013-2-loss#v8=60013,2,myopic,stress) · [How the planner works](docs/v8-planning.md) · [Reproduce](REPRODUCE.md)

## What the comparison establishes

Under the original uniform Cold distribution, Myopic already recovers as many assignments as a two-answer tree can on average. The [V8 registration](PROTOCOL-v8.md) tests a different question. Given a connector that can be mounted four ways, can a selector exploit a drawing while leaving the predictor untouched? In Ring, the phase is unknown. In Tile, either axis can be reversed. In Paired, either pair of sockets can be swapped independently. The first two are the primary and replication tests. The third measures transfer.

All selectors see the same public drawing within a condition. The unchanged Myopic policy ignores it. Targeted considers only physically supported possibilities **when valuing a question**. The predictor still uses the 840 initial programs, filters only on actual answers and deploys the first maximum-weight survivor. It can choose a program outside the drawing. At both checkpoints Targeted requires that for each supported device it either keep the controller Myopic would deploy or recover the device exactly. It simulates those branches without seeing any other policy's answers.

This provides extra information about the device. Although all 24 physical assignments remain represented and an individual socket on Ring or Tile could still be any command, the conditional set shrinks from 24 to four. The new evaluation histories are more demanding. The connector itself makes identification easier. The comparison separates these changes by repeating the seven earlier conditions on the same fresh histories, including a Cold start with no drawing.

## Results on unseen histories

We ran **2,560 fresh seeds** and **159,744 new pairs** across 26 families. V7 had 2,048 seeds and 112,640 pairs. Each new family has 6,144 pairs. Each of the [four primary families](docs/v8-cohort.md) requires 120–127 actions per history with at least ten armed edits and ten adjacent spent attempts. Only one event differs between the two histories and the correct outputs match until the last tick. A clean pair requires every action correct on both histories. Each comparison averages the four family rates equally and covers 62,914,560 seed–pair combinations.

| Condition | Replays | Targeted | Myopic | Gain in points [95% interval] | Winning / tied / losing seeds |
|---|---:|---:|---:|---:|---:|
| Ring | 1 | 33.85% | 19.99% | +13.86 [12.50, 15.18] | 364 / 2,196 / 0 |
| Ring | 2 | 100.00% | 70.52% | +29.48 [27.76, 31.17] | 812 / 1,748 / 0 |
| Tile | 1 | 34.47% | 20.22% | +14.25 [12.93, 15.55] | 375 / 2,185 / 0 |
| Tile | 2 | 100.00% | 69.39% | +30.61 [28.96, 32.32] | 841 / 1,719 / 0 |
| Paired | 1 | 38.22% | 20.21% | +18.00 [16.54, 19.39] | 516 / 2,044 / 0 |
| Paired | 2 | 99.14% | 68.46% | +30.68 [29.00, 32.39] | 851 / 1,709 / 0 |
| Stress | 1 | 21.23% | 21.17% | +0.07 [−0.87, 0.96] | 264 / 2,149 / 147 |
| Stress | 2 | 65.88% | 70.63% | −4.76 [−6.48, −3.07] | 269 / 1,883 / 408 |

Gains use the original unrounded rates. The pointwise 95% intervals resample training seeds and paired layouts together in 2,000 draws. Panels reuse seeds and histories. The seed–pair counts do not indicate independent replications.

All three reliable layouts passed the original consistency test at both budgets. Each gained in every primary family with a positive crossed lower bound. At least 256 seeds differed, more than 80% of differences were wins, the conditional win lower bound exceeded 50% and the overall loss upper bound was below 5%. **Most seeds tied.** No condition passed the stricter 2,048-win test or the one-replay promotion test, which includes 90% absolute accuracy.

For the three reliable layouts all 156 family comparisons at these two budgets improved on average across seeds, including the 22 older families. No individual primary pair was lost to Myopic. The [independent audit](docs/v8/audit.json) found 3,759 exact repairs and 11,601 byte-identical deployments across 15,360 valid-layout comparisons at one and two replays. At four and eight replays both methods recovered every device in all 11 conditions. See [family rates and costs](docs/v8/curve.csv), [comparisons](docs/v8/comparisons.csv), [seed counts](docs/v8/myopic.csv) and [all 24 assignments](docs/v8/bindings.csv). At one replay the gain was concentrated in 10 of 24 Ring assignments, 13 Tile and 15 Paired. The others tied.

## What did the longer plan add?

Validation selected Local on Ring, Tile and Paired. Local uses the diagram, maximizes the number of supported assignments that the predictor would actually deploy two answers later, and has no protection requirement. It measures what a one-unit approach can do with the new information.

| Condition | Local at 1 | Targeted minus Local | Local at 2 | Targeted minus Local |
|---|---:|---:|---:|---:|
| Ring | 52.64% | −18.79 points | 98.09% | +1.91 points |
| Tile | 50.26% | −15.79 points | 99.42% | +0.58 points |
| Paired | 50.65% | −12.43 points | 96.96% | +2.18 points |

**Local is the better one-replay choice for average accuracy on these reliable diagrams.** Targeted trades some early gains for protection and better second-replay averages. The second-replay leads over Local are too infrequent to pass the consistency test. This comparison changes protection and planning horizon together. It cannot isolate a causal effect of depth alone. The [all-mount calculation](docs/v8-planning.md) quantifies the cost of protection. At two replays it also certifies recovery of all four mounts for every Ring and Tile order in this finite model, even allowing independent Myopic tie decisions on different branches.

Peak scored the same as Myopic on the three structured conditions. Against Entropy, Targeted gained 12.91, 14.65 and 17.41 points at one replay and 67.96, 69.47 and 68.37 at two in Ring, Tile and Paired order. Entropy sometimes won individual seeds. The protection is specific to Myopic. Labels match at 74 and 76 on the diagram panels, including 72 trusted setup labels. Computation and input length can differ. Ring's first checkpoint averaged 251.16 events for Targeted and 250.98 for Myopic.

## Failure and fallback

Stress deliberately gives the planner a Ring drawing for an independently shuffled device. The diagram matched just 439 of 2,560 devices by chance. At one replay the interval includes zero. At two, Targeted lost on 408 seeds and dropped 4.76 points. At two replays it gave up 351 previously exact controllers while repairing 215 others. By the time an answer refutes the diagram, earlier purchases cannot be refunded. With an unreliable diagram the no-drawing policy is safer in this experiment.

With no diagram, Targeted and Local use Myopic by design. They bought the same questions and tied it at both budgets on all seven repeats. The one- and two-replay rates were Scan 64.64% / 93.51%, Fixture 64.66% / 93.51%, Open 62.91% / 93.58%, Burst 55.07% / 88.74%, Static 66.83% / 100%, Shuffled 63.38% / 98.07% and Cold 21.17% / 70.63%. No improvement over Myopic on those earlier tasks follows. The [original V7 policy and evidence](VERDICT-v7.md) remain available.

## Did the no-diagram fallback preserve V7 performance?

After the study closed, a [separate compatibility check](tools/apex_legacy.py) ran the frozen V7 Targeted policy with the same 2,560 seeds, menus, device bindings and answers as the seven V8 repeats. It looked up the compiled bytes in the V8 registry and read the corresponding sealed scores. This [descriptive check](docs/v8/legacy.csv) is separate from the registered comparisons.

The V8 Myopic fallback gained 2.28 points on Scan, 9.70 on Open and 2.61 on Burst at one replay. It lost 0.0012 points on Fixture. At two replays it gained 4.09 points on Burst and lost 1.58 on Open. On the latter, 75 seeds lost, 36 won and 2,449 tied. All other averages tied. No one fallback dominated every earlier schedule.

The existing V7 entry point remains unchanged. The [optional adapter](targeted_replay.py) calls V7 for every original condition and for untrusted connectors. A caller who knows the physical contract can explicitly select the registered V8 policy. This preserves old behavior without using held-out outcomes to pick a winner on a particular schedule. The adapter is outside the benchmark and does not change any scores above.

## Inspect a decision

* [Ring seed 60001](demo/live.html?archive=crossing-60001-1-win#v8=60001,1,myopic,ring) starts with 840 programs. Both selectors ask about the socket labeled SWAP, which actually cancels the pending edit. The answer leaves 360. Myopic asks about that socket again and keeps 120. Targeted tests the ARM socket and keeps 60, with the correct assignment first. Myopic fails at tick 20 of the displayed Crossing pair. [Questions](examples/v8/ring-win/questions.csv)
* [Tile seed 60007](demo/live.html?archive=crossing-60007-2-win#v8=60007,2,myopic,tile) illustrates a difference on the fourth purchase. [Paired seed 60008](demo/live.html?archive=crossing-60008-1-win#v8=60008,1,myopic,paired) illustrates a final-tick failure.
* [Stress seed 60013](demo/live.html?archive=crossing-60013-2-loss#v8=60013,2,myopic,stress) shows a loss with a misleading diagram. [Compare the ledger](examples/v8/stress-loss/questions.csv).
* For Local, open [seed 60002](demo/live.html#v8=60002,1,local,ring) and import the [one-replay loss](examples/v8/ring-local-loss/pair.json). For a second-replay gain use [seed 60049](demo/live.html#v8=60049,2,local,ring) with [this pair](examples/v8/ring-local-win/pair.json).

[Decisions](runs/v8/decision.json) · [Shortest witnesses](docs/v8/witnesses.csv) · [Independent checks](docs/v8-audit.md) · [Receipt](runs/v8/receipt.json) · [Viewer guide](docs/v8-viewer.md)

The experiment uses synthetic deterministic devices with a perfect hand-coded reference. Changed commands outside the four supported assignments, measurement noise and other predictors are outside the guarantee.
