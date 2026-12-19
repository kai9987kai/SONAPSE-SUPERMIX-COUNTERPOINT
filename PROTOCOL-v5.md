# COUNTERPOINT V5 · Two questions at a time

[The previous experiment](VERDICT-v4.md) failed to establish an advantage over Matched. Its weighted disagreement policy was stronger on sampled histories at one and two replay units, even though fewer controllers were correct on every possible input. Preserve those results and the V4 algorithm. Test a new joint fit and a two-question policy, with separate controls for their contributions.

## Decisions before acquisition

* The primary contrast is Targeted minus V4 Matched at **both 1 and 2 replay units** under the original 153-answer screen. Repeat both comparisons under the **99-answer lean screen** as a separate stress test. All comparisons within a panel use the same seeds, supervision budget and paired inputs. No pooling across starting budgets. A cross-panel claim requires both budgets in both panels.
* Use the mean of the four new families, equally weighted. A pair succeeds only when every action in both histories matches the reference. Report strict wins, ties and losses for all 512 seeds. Require positive gains in each family and a strictly positive lower end of the crossed two-sided 95% interval for either consistency test.
* **Historical strict test.** Require strict wins in at least 80% of all seeds (410 of 512). Keep this test even where many Matched controllers are already exact and cannot be beaten on any history. In V4, 192 of 256 were exact at two.
* **V5 consistency test.** Also measure how often Targeted wins when scores differ. Require at least 52 non-ties, at least 80% wins among them, a one-sided exact 95% lower bound above 50% on this conditional fraction, and a one-sided exact 95% upper bound at most 5% on losses among *all* seeds. Report the two criteria separately. Ties are never wins. Neither inconclusive nor tied outcomes establish superiority.
* **Promotion at one unit** requires V5 consistency at both budgets in the given panel and the following conditions against Matched, Random and the validation winner. Require 90% absolute complete-pair performance, at least a 10 percentage point gain, layout-only lower 95% endpoint above zero and at most two points loss each on ID and unknown. Fit in 512 bytes. Record C99 execution separately before deployment. Select the validation winner from all other controls by complete pairs across the two equally sized validation cells, then terminal pairs, then configuration order. Bind both winners and all training checkpoints before generating test cases.
* Compute complete-pair contrasts at 1 and 2 for every control. Other controls, terminal metrics, exactness, historical families and 4/8 replay snapshots are diagnostics. Keep all outcomes. No selection by test performance. Exact means agreement on every history by reachable product from reset, checked independently of the sample. Report exactness wins, ties and losses separately.

## What was changed

Reuse V4's deterministic task, signature grammar, 18 access anchors, known query and reset behavior, nine update events and 476-byte CPT1 output. In standard mode the initial 153 terminal replies are exactly the V4 schedule. In lean mode discard the entire 54-question partial screen for **every** arm, leaving the anchor replies and one fully queried additional edge per event. The question menus have 354 and 408 unobserved coordinates respectively. Every extra replay buys two actual terminal answers, including any duplicate word. Take snapshots on one nested acquisition path at 1, 2, 4 and 8. Record unique inputs and input lengths separately. Offline computation differs.

The [new learner](pinpoint/replay.py) filters V4's catalog to an elementary grammar. Derive the binary channel and its resting value from observed signatures. Permit identity, any single constant write, and one transposition or one bit complement gated by the non-resting binary value, returning that channel to rest. These 12 maps are a strong domain-specific assumption. Require distinct event maps and require the composition of maps in the supplied multi-event probe to reproduce its defining response from every anchor. No event ID is assigned an effect by the learner. Enumerate all whole programs compatible with these constraints and the paid coordinates. Weight each program by four to the power of the number of distinct operation kinds covered, plus one in the exponent for covering both binary writes. Deploy the highest-mass remaining program, with fixed enumeration ties.

For the first purchase of a unit, partition the programs by each possible response. For each branch, choose the next question maximizing the sum of the largest compatible program masses over its reply branches. Sum over the first branches and maximize this recoverable mass. After buying the first answer, choose the best one-question split on the actual branch. Break score ties by weighted disagreement, then by the original seeded menu order. Equivalent vote columns can share computation. With one or zero whole programs, use the broader V4 Matched rule to test the remaining assumptions. If the compact set becomes empty, use the V4 fit. The family could be wrong outside this task. No held-out histories, compiled reference transitions, oracle state IDs or other methods' replies enter acquisition.

| Arm | Questions | Deployed fit |
|---|---|---|
| Targeted | Adaptive depth-two recovery of full programs | V5 |
| Matched | Unchanged V4 weighted Gini | V4 joint |
| Previous | V4 Targeted | V4 joint |
| Refit | Independent, identical Matched transcript | V5 |
| Entropy | Greedy weighted Gini on the same whole programs and weights as Targeted | V5 |
| Random | Same individual menu shuffled uniformly | V5 |
| Steer | Independent, identical Targeted transcript | V4 joint |
| Weighted | V3 Weighted | V3 conditional |
| Predictive | Original V2 paired questions | V3 conditional |

Lean includes the first seven arms. The historical Weighted and Predictive comparisons retain the original screen in standard mode. An advantage over Matched alone cannot establish that planning beats weighted disagreement at the same fit. Entropy is the same-fit weighted control. Its name denotes Gini impurity, not Shannon entropy.

## Evidence and budget

Use development seeds 5001–5128, familiar cases only and the exact product for debugging. Explore distinct elementary assignments, two-step planning and structural priors. On lean development, a preference for covering both binary writes improved one-unit exact recovery over operation-family coverage alone. Retain this preference for every V5-fit method. Freeze [settings](configs/pinpoint-v5.json), scored sources and the development receipt locally before training the new contiguous 30001–30512 panel.

Use fresh disjoint histories with 3,072 pairs in each of 14 cells. The new [Braid, Burst, Latch and Partial families](docs/v5-cohort.md) run 110–127 ticks each, mixing active, inactive and consecutive edits. The ten retained generators are secondary. Verify exact history disjointness against V2–V4 archives, other V5 splits and shorter training inputs. Each training seed faces the same layouts. Compute 2,000 stratified paired bootstrap draws per comparison with seed 4018239. Resample whole layouts within families, whole training seeds, and both together, preserving paired observations. Report linear percentile bounds. Binomial bounds describe seed variation conditional on the fixed panel. No simultaneous coverage claim for exploratory contrasts.

Three local CPU training workers and up to three scoring threads. Seal per-seed answers, costs and program bytes. Deduplicate byte-identical programs in the case archive only, restoring every seed's weight for comparisons. Resume from unchanged completed checkpoints. Verify by retraining from recorded terminal replies, regenerating histories and recomputing case outcomes, exact products and all intervals. Preserve the seal and all negative findings. This is a local simulation, without external registration or a claim of domain-independent learning.
