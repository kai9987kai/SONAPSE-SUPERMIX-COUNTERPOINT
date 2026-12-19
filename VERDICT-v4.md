# V4 · Earlier recovery at a fixed supervision budget

**Targeted consistently beat V3 Weighted and Predictive on the registered test. The stronger promotion test failed.** At four replays the best validation control, Matched, reached the same 100% as Targeted. Matched had a higher mean at one and two replays on these particular test histories. Targeted recovered more controllers that were correct on every possible input at those two budgets.

[Explore the results](demo/focus.html) · [Inspect the lab](demo/live.html#v4=20003,1,matched) · [Protocol](PROTOCOL-v4.md) · [Full results](docs/v4/curve.csv) · [Comparisons and losing seeds](docs/v4/comparisons.csv) · [Reproduce](REPRODUCE.md)

## Results on the four new tasks

A pair passes only when every action of both histories is correct. Percentages average 12,288 paired layouts and 256 training seeds. W/T/L counts are strict training-seed comparisons with Weighted on the same layouts.

| Replays | Paid labels | Targeted | Weighted | W / T / L | Predictive | V3 Targeted | Refit | Matched |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 155 | 77.15% | 1.74% | 210 / 46 / 0 | 0.85% | 1.52% | 56.57% | 81.23% |
| 2 | 157 | 93.95% | 2.72% | 245 / 11 / 0 | 1.16% | 4.65% | 63.24% | 95.64% |
| **4** | **161** | **100%** | **5.53%** | **255 / 1 / 0** | **1.31%** | **16.83%** | **78.07%** | **100%** |
| 6 | 165 | 100% | 8.05% | 254 / 2 / 0 | 1.37% | 33.12% | 85.55% | 100% |
| **8** | **169** | **100%** | **10.15%** | **250 / 6 / 0** | **1.41%** | **52.14%** | **92.19%** | **100%** |
| 12 | 177 | 100% | 66.95% | 128 / 128 / 0 | 1.57% | 89.33% | 100% | 100% |
| 16 | 185 | 100% | 99.62% | 1 / 255 / 0 | 1.85% | 99.17% | 100% | 100% |
| 32 | 217 | 100% | 100% | 0 / 256 / 0 | 9.28% | 100% | 100% | 100% |

The two registered budgets exceeded the required 205 strict wins against Weighted. Gains in percentage points with crossed 95% intervals were **+94.47 [91.98, 96.73]** at four and **+89.85 [86.29, 93.12]** at eight. Both comparisons with Predictive won all 256 seeds. Every required family-level gain was positive. No seed lost to original Weighted at any recorded budget. At 32, all seeds tied. See the [decision](runs/v4/decision.json) and [all 32 interval comparisons](runs/v4/contrast.json).

## How much came from the question policy?

The previous Weighted implementation establishes the historical comparison. The new learner can infer a whole update across both data slots and the binary guard, using a hand-designed family of 94 transformations. This is a substantial structural advantage. All four joint methods share that fit.

* **Keep Weighted’s questions.** Refit received identical answers in identical order. At four replays this change alone raised the complete-pair rate from 5.53% to 78.07%. Targeted gained another 21.93 points over Refit, with 62 seed wins and 194 ties. The crossed 95% interval for this second gain was 17.14 to 27.08 points.
* **Keep the joint predictor and use its base weights for Gini disagreement.** Joint reached 71.52% at one, 87.50% at two and 99.22% at four. It tied Targeted at every later snapshot.
* **Match the predictor and acquisition weights.** Matched replaced the expected successor error criterion with weighted Gini. Its validation complete-pair rate was 100%. On the new test families, Targeted minus Matched was −4.08 points at one replay and −1.69 at two. The respective crossed 95% intervals were [−8.18, +0.15] and [−4.06, +0.69]. Both included zero. At four and eight, every seed tied. The required ten-point margin over the validation winner was absent. A general claim that the risk criterion beats weighted disagreement is unsupported.

Both methods pay for 153 common answers plus two more per replay including duplicates, and each compiled table is 476 bytes. At four replays Targeted used a mean 652.23 training input events versus 649.01 for Weighted. Offline search and input length differ. The comparison controls label count and deployment size.

## Why the exact and sampled scores differ

A reachable product search checks equivalence against an independently written deterministic reference from the reset state. At one replay, Targeted recovered **184 of 256** universally correct controllers versus **103** for Matched. At two the counts were **235** and **192**. By four both were **256**. Correctness here concerns this finite event language. A controller can pass many sampled cases while still failing a short sequence outside those cases. For example, Weighted tied on seed 20223 at four despite failing `FLIP_A QUERY_A`. Another controller can make one mistake that spoils every repeated-edit case. The mean over cases and the count of globally correct controllers therefore rank methods differently. [Shortest Targeted witnesses](docs/v4/witnesses.csv) include every non-equivalent snapshot.

Replay [Recovery](demo/live.html?archive=recovery#v4=20003,1,matched), [Masked](demo/live.html?archive=masked#v4=20030,1,matched) or [Relay](demo/live.html?archive=relay#v4=20003,4,weighted) directly. You can also import the files below via **Open pair JSON** in the [V4 continuous lab](demo/live.html#v4=20003,1,matched). Each folder also contains both CPT1 files and the charged questions.

| Seed, budget | Observed reversal | Archived pair |
|---|---|---|
| 20003, 1 | Targeted asked about two flips. Matched probed a swap and a flip. Targeted missed the swap. | [Recovery, first error at tick 12](examples/v4/matched-win/pair.json) |
| 20030, 1 | After the same first probe, Targeted tested a flip on a filled slot while Matched asked about cancellation. Matched missed the flip. | [Masked, first error at tick 31](examples/v4/targeted-win/pair.json) |
| 20003, 4 | The additional probes resolved Targeted’s uncertainty. Original Weighted still made a mistake. | [Relay, first error at tick 14](examples/v4/weighted-comparison/pair.json) |

## Verification

The full recorded-answer replay reproduced the controller bytes, every archived case and all bootstrap endpoints. The independent audit checked the point estimates and the decision. The [two C99 builds](docs/v4-native.md) agreed over 2,761,039,872 execution steps each for Targeted, Weighted and Joint at four and eight. Other arms and budgets received the Python checks.

## Limits and evidence

The [four new families](docs/v4-cohort.md) require six consequential edits per history, including sequences with rearming, overwritten distractors, resets and missing values. Six retained generators supply another 18,432 pairs. The [case audit](runs/v4/locked-audit.json) covers 61,440 histories with 4,666,368 input ticks per controller. Histories are fresh within this synthetic benchmark. The underlying operations, access words and probe grammar are known. The strong structural prior includes the true update types. The reference itself achieves 100%. This is evidence about learning efficiency under these assumptions. It establishes no general transfer outside the task.

The [configuration](configs/focus-v4.json), [source freeze](configs/freeze-v4.json) and development receipt were committed locally in `ea34bd4` before the 256-seed run. The [validation selection](runs/v4/selection.json) bound all training checkpoints before [acquisition](runs/v4/acquisition.json). The [final seal](runs/v4/receipt.json) covers 1,295 files. The [statistical procedure](docs/v4-stats.md) resampled layouts within each family and training seeds, keeping comparisons paired. Lower-budget comparisons outside the registered decision are exploratory. Local timestamps and checksums support reproducibility and do not constitute external registration.
