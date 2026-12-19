# V5 · Can Targeted beat V4 Matched with one or two replays?

**Yes on average at both budgets, with no losses in the 512 seed totals.** Under the original starting conditions, many seeds were already solved by Matched. Targeted tied those seeds. The historical requirement to win 80% of *all* seeds failed there. With less initial supervision, Targeted won all 512 seed totals at each budget. The new predictor accounts for most of the gain. The stronger same-predictor comparison failed the promotion requirement in both conditions.

[Explore both panels](demo/pinpoint.html) · [Open the reduced-data comparison](demo/pinpoint.html#lean) · [See a genuine loss](demo/live.html?archive=braid-30002-1-loss#v5=30002,1,matched,lean) · [Reproduce](REPRODUCE.md)

## Results on unseen compositions

Each trial starts with the same answers for both methods. One replay purchases two more terminal answers. Each score is the fraction of paired histories with every action correct in both members, averaged over four equally weighted new families and all 512 seeds. Each row contains 6,291,456 seed–pair outcomes. The same layouts recur across seeds, so the analysis resamples training seeds and whole paired layouts together.

| Initial labels | Replays | Total labels | Targeted | V4 Matched | Gain in points [crossed 95% interval] | Seed wins / ties / losses |
|---|---:|---:|---:|---:|---:|---:|
| Standard 153 | 1 | 155 | 100% | 52.60% | +47.40 [43.64, 51.00] | 295 / 217 / 0 |
| Standard 153 | 2 | 157 | 100% | 78.26% | +21.74 [18.73, 25.04] | 139 / 373 / 0 |
| Lean 99 | 1 | 101 | 93.32% | 4.25% | +89.07 [86.82, 91.28] | 512 / 0 / 0 |
| Lean 99 | 2 | 103 | 100% | 5.59% | +94.41 [93.44, 95.34] | 512 / 0 / 0 |

All four comparisons had a positive mean gain in each family. The [V5 consistency criterion](PROTOCOL-v5.md) passed in both panels. It requires at least 10% of seeds to differ, at least 80% wins among those differences, two binomial bounds and a positive crossed lower bound. The historical test requires 410 strict wins. Under standard supervision, Matched already matched the reference on every possible input in 217 seeds at one replay and 373 at two. No controller can beat those perfect seeds. The lean panel passed both tests.

A seed win does not imply a win on every pair. At one lean replay, Targeted alone solved 5,605,423 seed–pair outcomes and Matched alone solved 1,905. In the other three rows there were no Matched-only pairs. See [every seed total](docs/v5/matched.csv), [all budgets](docs/v5/curve.csv), [uncertainty and losses](docs/v5/comparisons.csv) and [machine-readable decisions](runs/v5/decision.json).

## Which change made the difference?

The V5 predictor uses a deliberately strong prior over the task. It searches for distinct elementary updates that together reproduce the supplied probes. The two-question policy chooses the first question using the best possible next question for each reply. The learner receives only paid terminal answers. Each deployed program remains 476 bytes.

| Method | Standard 1 | Standard 2 | Lean 1 | Lean 2 |
|---|---:|---:|---:|---:|
| Targeted | 100% | 100% | 93.32% | 100% |
| Entropy, weighted disagreement on the new predictor | 100% | 100% | 90.46% | 100% |
| Refit, Matched questions with the new predictor | 99.05% | 100% | 75.73% | 76.33% |
| Random questions with the new predictor | 98.66% | 98.85% | 69.01% | 73.50% |
| Steer, new questions with the V4 predictor | 49.82% | 75.98% | 4.07% | 5.22% |
| Previous, V4 Targeted | 74.88% | 90.56% | 7.34% | 16.80% |
| Matched, V4 weighted disagreement | 52.60% | 78.26% | 4.25% | 5.59% |

* **Changing the predictor** while keeping the actual Matched questions raised standard one-replay accuracy from 52.60% to 99.05%. Keeping the V4 predictor with the new questions reached 49.82%. Under standard supervision, much of the improvement comes from stronger structural assumptions.
* **Changing which questions are bought** helped most with fewer starting labels. Compared with Refit, planning gained 17.59 points at one lean replay and 23.67 points at two.
* **Holding the new predictor and weights fixed**, planning beat greedy weighted disagreement by 2.86 points at one lean replay [1.53, 4.40]. That was 15 strict wins, 497 ties and no losses. The methods tied on every seed in the other three comparisons. Entropy won [validation](runs/v5/selection.json) in both panels. Neither panel reached the required ten-point promotion margin over it. This diagnostic effect does not establish a general planning advantage.

## A failure you can reproduce

At one lean replay, 477 of 512 Targeted controllers were globally exact. The remaining 35 compiled to a single alternative table. Its only difference was exchanging the effects of CANCEL and IDLE. All 35 failed the same shortest sequence.

~~~text
SET_A0  ARM  CANCEL  SWAP  QUERY_A
~~~

The correct final answer is LEFT. After cancellation the swap should be inactive. The wrong table leaves the command pending, swaps the known bit into the empty slot and returns UNKNOWN. The second replay resolved this ambiguity in every tested seed. [All shortest failures](docs/v5/witnesses.csv) are available.

On lean seed 30002, Targeted solved 279 of 12,288 primary pairs and Matched solved 277. Both had low accuracy despite the strict seed win. Open a recorded case where [Targeted alone succeeds](demo/live.html?archive=braid-30002-1-win#v5=30002,1,matched,lean) at tick 63, followed by one where [Matched alone succeeds](demo/live.html?archive=braid-30002-1-loss#v5=30002,1,matched,lean) at tick 20. Under standard supervision, [the same seed](demo/live.html?archive=burst-30002-1-win#v5=30002,1,matched,standard) gives 12,288 vs 3,835. The [lean win](examples/v5/lean-win/questions.csv), [lean loss](examples/v5/lean-loss/questions.csv) and [standard](examples/v5/standard-win/questions.csv) exports include every charged question.

## Scope and evidence

The frozen [design](PROTOCOL-v5.md), [configuration](configs/pinpoint-v5.json), [source digests](configs/freeze-v5.json) and development evidence preceded fresh training in local commit `a66983e`. The [acquisition binding](runs/v5/acquisition.json) fixed both validation choices before the 43,008 test pairs. The new [Braid, Burst, Latch and Partial families](docs/v5-cohort.md) contribute 12,288 pairs, each history 110–127 events long. Ten retained families contribute 30,720 fresh secondary pairs. The [case audit](runs/v5/locked-audit.json) covers 86,016 histories and 7,625,466 events per table. [The seal](runs/v5/receipt.json) retains the 32,768 trained snapshots through 1,809 distinct byte strings.

The task and probe grammar were known. The 12 elementary maps include the true operation types, and the preference for distinct maps and paired binary writes was chosen in development. Action assignments are learned. Structural assumptions may fail under different operations or aliases. This is a bounded synthetic result. The task reference itself can achieve 100%. Training input lengths and offline search are not equalized. For example, at one lean replay the mean input lengths were 373.89 vs 372.27 events. Only terminal answer count and deployment size were matched.

[Statistical details](docs/v5-stats.md) · [Independent audit](docs/v5-audit.md) · [All 28 paired contrasts](runs/v5/contrast.json) · [Execution log](LEDGER.md)
