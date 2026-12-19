# COUNTERPOINT 2 · pending edits

## Question and decision

Under the same terminal-query budget, does prioritizing disagreements give better unseen full-trace accuracy than fitting the **same conditional predictor** to randomly chosen replay edges? Version 1 remains closed. This registration uses new state semantics, layouts, seeds, scores and a separate command. No label from the v1 evaluation enters training.

* **Primary** is targeted minus predictive, budget 16, complete paired traces on the three equally weighted shifted cells. One error anywhere on either history loses the group, including failures to abstain and stray actions. Keep v1-style both-correct terminal scores separate.
* Require a mean advantage of at least 10 percentage points, paired 95% lower bound strictly positive, targeted at least 90% absolute, and no more than two points loss each on familiar and missing-information complete pairs. Use 1e-12 slack on inclusive cutoffs only. The program must fit 512 B. A smaller positive effect can be reported as an observed gain without passing this gate.
* For a broader promotion claim **also** require this gate against the strongest validation-selected control and native parity within the 4 KiB incremental cap. Select by pooled complete pairs on equally sized familiar and missing-information validation cells over all seeds, then terminal pairs, then configuration order. Keep this comparison even if the predictor does poorly. Report the v1-style predictor, uncertainty-only policy and primary terminal contrast separately. Only the fixed primary is confirmatory. No selection of budget, shift, test metric or training seed after acquisition.
* Compare 10 training seeds at nested budgets 4, 8, 16 and 32. Each seed controls the probe and replay schedule. Use all seeds. No adaptive stopping, post-test changes or retries with new seeds. No promotion if a required seed or artifact is missing. A new experiment requires a fresh test key and preregistration.
* Paired resampling averages training seeds within each independent layout and draws with replacement within each of the three shifted cells. Use 10,000 draws, linear percentile intervals and RNG seed 834013. Report separate per-seed and leave-one-seed-out estimates and a crossed sensitivity resampling seeds as well as layouts. Layouts, seeds, histories and ticks are never pooled as independent replicates. Layout subtypes are balanced by design. The group interval is conditional on this seed panel and simulated grammar.

## New task and scope

[Pending edit semantics and layouts](docs/v2-task.md) define the observation contract. The [generator](challenge/layouts.py) is fixed by source hash. On the new alphabet a guarded swap or flip can require a command from the distant past. Include queries while information is missing, at intervening edits and after reset. Exactly one input differs within each equal-length pair. Both members end with identical idle tokens and query. Require disjoint complete histories across all splits. Development has 96 groups per familiar cell, validation 192 and the locked file 384 per cell. Only the locked file includes chain, interrupt and transfer, each with two different edits separated by an explicit command or reset. No training word has that composition. The training assay can include an additional **unarmed** flip.

The task uses symbolic labels, no neural tuning or feedback from test results. A controller observes only the current event and its memory row. No action history, future events, flags, group IDs or reference state are passed. The old C interpreter reads the same wire shape. Event meanings differ, so retain the task and controller together. The claim concerns replay and supervised acquisition only. Live browser streams are exploratory and excluded.

## Equal-cost labels and different ways of choosing them

All methods have the same supplied access tree and tests. Nine clean prefixes are empty, A0, A1, B0, B1 and the four A-then-B combinations. Append ARM to each to obtain nine more. A signature is the two elementary query answers and the answer to SET_A0, FLIP_A, QUERY_A. This third test exposes a pending edit even when both slots are missing. The XOR answer is also queried to populate outputs. The supplied grammar fixes query preservation, WAIT and RESET. Each learned artifact stores all 18 rows (476 bytes including header). Neither the flag nor an oracle ID is available to the learner.

1. Charge 72 anchor labels. Infer 17 spanning edges from anchor prefixes. Select one random remaining edge per non-query, non-reset event and ask all three signature questions for 27 more labels.
2. Sample six further edges per event without replacement and reveal **one** random signature coordinate on each. All arms pay 54 labels, fit this entire partial screen and override predictions on recorded coordinates. Mark a residual when the predictor from step 1 disagrees with a revealed answer. The screen does not disclose either remaining answer.
3. Each replay selects a distinct partially observed edge and buys its other two labels. Total charges are 161, 169, **185**, 217 terminal queries per arm. Reuse partial evidence across budgets along one nested path. Charge duplicate word queries as calls. Report word lengths and unique counts separately. The guarantee is equal labels, fit opportunities and deployment size. Variable input ticks, policy search cost and wall time need not match.
4. Predict each successor coordinate by the minimum-error rule among identity, constants, copying or complementing a compatible coordinate, or branching on one coordinate's value to choose two such rules. Complement preserves UNKNOWN. Deduplicate by predictions on the anchors, with deterministic first-rule tie breaks. The resulting signature identifies a row. The version space for uncertainty includes all distinct tied rules.

| Arm | Completion and selection |
|---|---|
| targeted | Conditional predictor. Refit each round. Prefer original residuals, then higher summed Gini disagreement of tied rules on the two unobserved coordinates, then shorter screened word and shuffled order. |
| predictive | Identical conditional predictor with uniformly shuffled distinct edges. This is the fixed direct comparator. |
| adaptive | Identical to targeted with residual priority removed. Isolates uncertainty seeking. |
| shortest | Conditional completion and the shortest residual words first, followed by shuffled filling. A simpler targeting ablation outside control selection. |
| coverage | Conditional completion with balanced replay counts across event IDs. |
| original | V1 copy-own-or-constant predictor on the new signatures, same shuffled edges as predictive. |
| uniform, plain | Preserve unspecified coordinates. Use the same shuffled order or fixed lexicographic order respectively. |

Record the exact specification as a ceiling and prove the last-eight-observations bound. Do not present the supplied decomposition as automatic discovery. As an engineering diagnostic after fitting, traverse each table's product with the reference and retain a shortest witness for any disagreement.

## Freeze and operation

The first three seeds on familiar development layouts check feasibility. A pilot found non-ceiling scores and variation by seed. Keep the same settings. Before validation or held-out evaluation, commit [the configuration](configs/challenge-v2.json), this protocol and the source digest list. Store per-seed transcripts and controller digests before checking validation. Bind the validation choice to the checkpoints before generating locked groups once. CPU only, no network. Allow 15 minutes locally, stop at a seed boundary if necessary. Repeat the same command to reuse checkpoints. Verification replays saved labels and checks reconstructed inputs. A second execution in a separate folder is only reproduction, never new evidence.
