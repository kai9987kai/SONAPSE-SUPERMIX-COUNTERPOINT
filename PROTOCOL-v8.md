# V8 · Can targeted questions improve on Myopic with a fixed predictor?

V7 Myopic already maximizes the number of device assignments recovered by two answers among equally likely leaders. With 24 equiprobable Cold assignments and only binary splits of the leaders, four is the ceiling. Longer planning alone cannot raise it. V8 tests a specific source of additional information, a public connector drawing. Is it possible to benefit from this information when **only the question selector** can use it? Keep the seven original conditions as explicit controls. Include a one-unit planner that also exploits the drawing and a stress condition with unreliable drawings.

## Registration and resources

After development, bind the [configuration](configs/apex-v8.json), this protocol, the [cohort](docs/v8-cohort.md), all scored source and prior receipts before acquiring validation and locked data. Use all 2,560 seeds from 60001 through 62560 inclusive. Use four training processes and three scoring threads on the local CPU. Save a checkpoint per seed. If training exceeds 900 seconds, inspect and resume the same campaign. No early stopping, retuning, feedback from locked trials or changes to thresholds. Development seeds 8001–8192 and simulated hypotheses were used to explore connector constraints, scheduled slots, parity, transpositions and preserving exact successes alone versus entire deployments. These motivated the structured tests. Do not claim a random sample of all possible constraints.

## Matched conditions

Start from the [V7 setup](PROTOCOL-v7.md) including coordinates, charge, windows, calibration, seeded tie order and held-out canonical scoring. The same 840-program V5 predictor is mandatory for every policy. Use the same trusted setup, program rules and weights. Keep all survivors consistent with a buyer's actual answers. At a checkpoint deploy the earliest maximum-weight survivor, compiling to the same 476-byte CPT1 format. **Never filter or reorder the predictor using a drawing.** The harness alone generates the device. Only the bracketed device event between trusted setup and suffix is remapped. Replay means two real terminal answers. Follow one nested path through 1, 2, 4 and 8 replays. Within a panel, seed and budget, labels match exactly. Offline computation, event counts and repeated displayed strings can differ.

The first four panels have the Cold menu and 72 trusted labels, no device screen, then unrestricted purchases. Each selector has access to the same public order of physical sockets, generated as Random(seed + 227411).sample((4,5,6,8),4), independently of the private mount. The roles in the diagram are 0 to 3 in order ARM, CANCEL, SWAP, IDLE, identifiable as the two guard writes, guarded exchange and identity. For the first three conditions the harness privately draws z from 0 through 3 using Random(seed + 310513).randrange(4). Index the drawing positions by i starting at zero.

| Panel | Role at position i | Purpose |
|---|---|---|
| Ring | (i + z) modulo 4 | Primary. Unknown rotation |
| Tile | i XOR z | Required replication. Two independent axis reversals |
| Paired | i XOR bit floor(i/2) of z, least significant bit first | Transfer. Two independent swaps within labeled pairs |
| Stress | V7 shuffle independent of the diagram | A purported Ring drawing accompanies an unrelated device. It may agree by chance |

Each valid drawing permits four assignments. In Ring and Tile every individual socket can still have every role. Over drawing orders all 24 bindings occur with equal probability by design. This is **easier conditional identification** than a completely anonymous device. The harder histories and more seeds address a separate question. Stress uses the identical device and menu as Cold. Ring and Stress present the same information to the selector before its first purchase.

Also repeat Scan, Fixture, Open, Burst, Static, Shuffled and Cold exactly as [V7](PROTOCOL-v7.md) with fresh seeds, no drawing, same V7 shuffled key across those panels and the same initial labels and windows per panel. No arm receives the mount or the key. The software uses separate PRNG streams for reproducibility, with no claim of secrecy against a policy that explicitly reconstructs the runner from the seed.

## Policies

* Myopic uses the unchanged V7 two-answer planner at each of the first two units. It maximizes the number of nonempty leading groups after the unit and breaks ties by Peak. Peak uses V6 leading Gini then full weighted Gini. Entropy maximizes full weighted Gini. Random buys the first available coordinate.
* Targeted simulates Myopic on the predictor's hypothetical responses. For each of the four supported hypotheses and at both focal checkpoints require either the same controller Myopic would deploy there or exact recovery of the hypothesis. Among feasible four-answer trees maximize the number of supported correct deployments at one replay, then two. At a leaf count one if and only if the earliest surviving leader belongs to the supported set. Off-drawing survivors still compete for deployment. Tie by Peak including seeded order. The guarantee is conditional on the deterministic device satisfying the drawing. Check it against recorded bytes and reachable product equivalence. Report failures on Stress.
* Local is the drawing-aware ablation. It maximizes that same supported recovery count for just the current two-answer unit, with no protection and the same tie order. It is a stronger control for the value of extra lookahead. Report both gains and losses against it.
* When all supported hypotheses are refuted, Targeted and Local use Peak. With no drawing both use Myopic throughout. All planning policies switch to Peak after the first four answers. Retain V7's singleton fallback for directed policies. Buy all answers even if the prediction is already exact.

## Evidence and decisions

After binding all checkpoints, select the strongest validation control at one replay per panel on 1,024 pairs per familiar family using V7 rules. Then acquire 6,144 fresh pairs per family, 26 families in all. Reject history reuse within or across splits, prior campaigns and training. Require every action correct on both histories. Average the four [new primary families](docs/v8-cohort.md) equally per seed. Retain all family rates and first errors. Report exact product checks as a separate outcome.

Apply the [existing statistical rules](docs/v5-stats.md) separately at one and two replays against Myopic. Require positive gains on all four primary families, a positive lower crossed 95% bound, at least 256 differing seeds, wins on at least 80% of differences, one-sided exact conditional win lower 95% bound above 50% and overall loss upper 95% bound at most 5%. Strict requires 2,048 wins among all seeds with positive family gains and crossed lower bound. Require Ring and Tile at both budgets for replicated consistency. Universal improvement requires all 11 panels. One-replay promotion also requires at least 90% absolute, a ten-point gain, positive paired layout lower bound and at most two points lost on each familiar family against Myopic, Random and the validation winner.

Use 2,000 paired bootstrap draws with seed 81012257, resampling training seeds, paired layouts within primary families and both together. Restore all seed weights after collapsing duplicate table pairs. Pointwise intervals only. Seeds, subjects and histories are shared across comparisons. Verify from recorded labels, model bytes, case outcomes, an independent predictor and native checks. The exact hand-coded reference remains a control. Limit conclusions to these synthetic devices.
