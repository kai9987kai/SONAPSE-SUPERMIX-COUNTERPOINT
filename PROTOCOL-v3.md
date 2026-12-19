# COUNTERPOINT v3 · Do targeted questions win consistently?

The v1 tie and v2 seed reversals stand. The supplied 18 access histories, probe grammar, deterministic task, controller compiler, threshold of 16 replay units and three primary shifts are retained from [v2](PROTOCOL-v2.md). The new intervention changes **which answers are purchased**. No earlier learned weights or test cases enter training.

## Claims frozen before validation and test

* **Consistency against predictive completion** uses paired complete histories on chain, interrupt and transfer, equally weighted. One stray response anywhere in either history loses that pair. For each of two comparisons separately require at least 80 strict wins across 100 new training seeds, a positive mean difference in each of the three shifts, and a strictly positive lower end of the two-sided crossed 95% bootstrap interval. Ties are never wins. Both comparisons must pass. Predictive is the unchanged v2 shuffled-edge baseline. Random gets the same expanded question menu and identical conditional fit as the new Targeted. This intersection prevents attributing a larger menu alone to a better policy.
* **Promotion** additionally retains the v2 mean gap of at least 10 percentage points, positive layout-only lower 95% bound, at least 90% absolute complete accuracy and at most two points loss on each of familiar and missing-value cases. Apply these to Predictive, Random and the validation winner. All compiled programs must fit 512 bytes. Require the consistency result. Native portability remains a separately reported engineering prerequisite to deployment. A pass against a fixed comparator need not beat the best alternative.
* **Strongest control** is selected at 16 units among every other arm, including other active methods. Maximize pooled complete pairs on equal validation cells, then both terminal answers, then first in [configuration order](configs/frontier-v3.json). Bind selection and checkpoint hashes before locked generation. No post-test method, metric or seed selection.
* Report all seeds and all nested budgets of 4, 8, 16 and 32. Other budgets, the final-answer metric, Previous, Paired vs Predictive and the new cascade cell are diagnostic. Exhaustive reference equivalence on each fitted table is a separate diagnostic. The reference is an attainable ceiling for this synthetic domain. It is supplied with the task rules.
* The paired bootstrap averages the fixed panel within layouts. Resample layouts within each shift. Within each contrast use the same draws for both methods and all seeds. The crossed version also resamples 100 seeds with replacement, once per replicate across all shifts. The seed-only version holds layouts fixed. Use 10,000 draws, RNG seed 9126817, linear percentile endpoints. See [statistical details](docs/v3-statistics.md). Do not count seed × layout cells as independent samples. Intervals describe this simulated generator and training schedule.

## What counts as a replay

The common 153 paid terminal replies, spanning edges and signatures follow the exact v2 design. In one unit each arm buys **two terminal answers**. Pay for every call including duplicates. Total budgets are 161, 169, 185 and 217 labels. A question consists of a supplied prefix, a non-query event and one of three supplied probes. Queries preserve state. WAIT, RESET and query handling are structural conventions. Learned artifacts always store 18 rows of 13 state/output pairs and an eight-byte header. Equal label and deployment costs allow differences in offline hypothesis search, unique words and input lengths.

The old menu contains 54 partially observed edges. Each costs both of its remaining labels. The new menu comprises all 354 individually unobserved coordinates outside the spanning tree, fully bought edges and already screened coordinates. Two questions may concern different edges, and the second can depend on the first reply. All single-question methods share one seeded shuffle for tie breaking. Training can see only its own answers. The screen uses the existing seed schedule. Neither the reference transition IDs nor layout generation are accessible to the learner.

## Intervention and controls

The v2 conditional predictor orders unique rules on the anchor signatures. Each event and signature coordinate is fit separately. It uses the first consistent rule when one exists. For acquisition, assign weights to distinct rules by first applicable class. Identity receives 64000, a constant 16000, copying or complementing a compatible signature coordinate 4000, a binary guard choosing between such a mapping and identity 3000, and all remaining rules 1. This is a strong hand-selected structural preference inspired by the task. The preference uses no operation IDs. These weights do not reorder Targeted's deployed fit.

For a column write W for total weight of surviving rules and R(i) for total weight strictly later than rule i in fit order. For each possible answer y, V(y) is the total compatible weight and D(y) is the sum of R(i) for rules contradicted by y. **Targeted** maximizes sum over y of V(y) × D(y), divided by W × (W + sum of R(i)). This favors contradictions that remove early competing rules with plausible alternatives behind them. Recompute after each answer. Round question scores to twelve decimals before seeded tie resolution. It is a heuristic for acquisition, with no optimality claim.

| Method | Question policy and fit |
|---|---|
| Targeted | New individual questions scored by weighted removal of earlier rules |
| Predictive | V2 random distinct paired edges |
| Random | Uniform shuffle over the same individual questions as Targeted |
| Uncertainty | Individual questions maximizing unweighted Gini disagreement |
| Previous | Original v2 residual-first targeted replay |
| Shortest | V2 shortest residual first |
| Adaptive | V2 uncertainty over paired screened edges |
| Coverage | V2 paired replay balanced by event |
| Weighted | Individual weighted Gini disagreement with the same structural weights |
| Paired | New question scores summed over the two missing coordinates of each original screened edge |
| Prior | Same random individual questions as Random, then choose the highest-weight consistent rule during fitting |

## Acquisition and accounting

Use only seeds 3001–3024 for development. Exploratory development tried weighted elimination and a one-step expected error heuristic on familiar cases. Keep weighted elimination for its simpler fit-order calculation and stronger intermediate eight-unit familiar score. The larger panel uses contiguous seeds 10001–10100 exactly once with no exclusions. Development has 128 pairs per familiar cell and validation 512. Generate the six locked cells only after registration and control selection. Each has 2,048 pairs. The extra cascade cell requires three activated edits, a spent guard and cancellation. It has no weight in the primary estimate. Use fresh keys, disjoint exact histories and the [case audit](docs/v3-cases.md). The five retained families have familiar generators, so new draws probe the same distribution. Only cascade changes the structure of the evaluation.

Freeze the scored sources and configuration with the development seal in a local commit. Use CPU execution on one host. Resume by repeating the same command after interruption. Reuse all complete training checkpoints and reject changed hashes, cohorts, selections and case outcomes. All models precede validation. Store per-seed queries, costs, compiled bytes, first failures and terminal labels. Independently verify by replaying recorded replies and by comparing raw case records against the tables. Local timestamps are procedural. No claim of external registration or generalization to other domains.
