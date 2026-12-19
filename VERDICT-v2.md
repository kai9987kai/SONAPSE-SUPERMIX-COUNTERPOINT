# COUNTERPOINT v2 · What targeted replay bought

**Targeted replay beat the matched predictive baseline on the registered average. The evidence falls short of a reliable win across new training schedules.** The promotion decision is **fail**.

[Explore the saved cases](demo/challenge.html) · [Run a live experiment](demo/live.html) · [Read the preregistration](PROTOCOL-v2.md)

## The comparison

At 16 replays each method had 185 terminal labels and a 476-byte controller. All ten training seeds faced the same 1,152 previously unseen pairs with interrupted, chained or transferred edits. A complete pair requires every action of both histories to be correct, including abstention. The score below gives each seed and shifted task equal weight.

| Measure | Targeted | Comparator | Gain in percentage points |
|---|---:|---:|---:|
| **Complete pairs vs Predictive** | **23.80%** | **13.54%** | **+10.26** |
| Both final answers vs Predictive | 29.73% | 23.52% | +6.22 |
| Complete pairs vs Adaptive | 23.80% | 15.23% | +8.58 |
| Complete pairs vs the v1-style predictor | 23.80% | 7.50% | +16.30 |

The first row is the registered primary comparison. All differences use unrounded rates. Targeted passed 2,742 of 11,520 seed–pair evaluations. Predictive passed 1,560. Of these evaluations, 1,627 favored only Targeted and 445 favored only Predictive. The same pairs recur across seeds.

**Uncertainty matters.** The stratified paired bootstrap over layouts puts the 95% interval at **+9.63 to +10.89 points** for these ten seeds. Resampling seeds as well gives **−1.04 to +23.70**. Five seeds favored Targeted, three tied, and two favored Predictive. Seeds 139 and 193 contributed 1,105 of the 1,182 net gains. Omitting those two together leaves +0.84 points. This deletion is a descriptive sensitivity check. The registered estimate includes every seed.

**Decision.** Targeted cleared the ten-point mean threshold against Predictive, with a positive layout-only lower bound. It gained 3.54 points on familiar pairs and 3.65 on missing-information pairs. It still missed the 90% absolute threshold by 66.20 points. Adaptive won [validation](runs/v2/selection.json) by just one complete pair over Coverage. The advantage over Adaptive also missed the ten-point requirement. A simpler targeting variant, Shortest, scored 24.75% on the primary layouts. It was outside control selection. There is no basis here for preferring the more complex targeting rule over every alternative.

## What changed after the v1 tie

The [original study](VERDICT.md) remains a tie. V2 adds an edit flag that can survive writes and questions. Swaps and flips consume it. Two histories can report identical register values now and require different actions later. The [exact proof](docs/v2-proof.md) shows why 18 memory states are necessary and sufficient. It makes no guarantee about the quality of a learned table.

The two main arms use identical conditional completion rules, the same partial observations, the same nested budgets and the same deployment format. Targeted prioritizes observed disagreements and then uncertainty. Predictive selects distinct edges in shuffled order. This isolates the acquisition rule within a supplied access tree and probe grammar. Both spent the same label budget. The number of input ticks, unique queries and offline search work can differ. The [cost and error breakdown](docs/v2-diagnostics.md) includes all four budgets and [1,600 cell rows](docs/v2-cells.csv).

## Try to falsify a stronger claim

In the [explorer](demo/challenge.html), leave the defaults and inspect Chain 1, pair 769. Targeted gets every action right. Predictive first reports RIGHT for B at tick 42 of history B when LEFT is required. Select seed 127 and **Comparator alone passes** to examine a reversal. Switch to final answers to see how a correct ending can hide earlier mistakes.

A separate [exhaustive check](docs/v2-dominance.md) asks whether either program gets every single history right that its peer gets right. At the primary budget, seven seeds have counterexamples in both directions. Two have equal sets of clean histories. On seed 211 Targeted strictly extends Predictive, even though their benchmark scores tie. For seed 113, `SET_A0 ARM SWAP QUERY_B` favors Targeted, while `SET_A1 SWAP QUERY_A` favors Predictive. This post-run diagnostic concerns all finite histories on these tables, with no probability distribution attached.

## Evidence and scope

The [frozen source](configs/freeze-v2.json) preceded validation and a single locked acquisition. The [receipt](runs/v2/receipt.json), [contrasts](runs/v2/contrast.json), [proof](runs/v2/certificate.json), [program witnesses](runs/v2/products.json) and [reproduction steps](REPRODUCE.md) support independent inspection. The [C99 checks](docs/v2-native.md) reproduce the learned actions, including mistakes. The continuous lab generates a separate exploratory stream. Its scores cannot change this result.

The experiment measures supervised acquisition for small deterministic controllers on simulated histories. It does not establish neural transfer or a general benefit of replay. A useful follow-up would preregister a larger independent panel of training schedules and compare Shortest with both Targeted and Adaptive on fresh layouts. The present cases are spent.
