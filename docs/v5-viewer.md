# Reading the V5 results

Open [The first two replays](../demo/pinpoint.html) directly from the demo folder. The explorer reads paired counts locally and loads controller bytes only when you open Live lab. Keep both data scripts with the pages.

## Keep the starting budgets separate

**Standard** starts each training seed with 153 shared answers. **Lean** removes 54 screening answers from every method, leaving 99. Each additional replay costs two terminal answers. The first two checkpoints therefore cost 155 and 157 labels under Standard, or 101 and 103 under Lean. Both panels face the same test pairs. Treat Lean as a separate stress test. Do not pool seeds across panels or select the better result.

The fixed comparison is Targeted minus Matched. A clean pair requires every action in both histories to be right. Each of 512 training seeds faces 3,072 pairs in each of four equally weighted families, [Braid, Burst, Latch and Partial](v5-cohort.md). A gain of one percentage point (pp) is a 0.01 difference in clean-pair rates.

The main panel shows both percentages and the number of exact controllers. Exact means agreement with the reference after every possible history from reset. A perfect score on a finite sample alone cannot establish that. Identical program tables can be stored once. Every training seed still receives its full weight.

## Count the ties

A win requires a strictly higher paired score for that seed. A tie means identical totals before rounding. Two tied methods can make different errors. Select a win, tie or loss count to inspect that subset.

* The **strict test** requires at least 410 wins among all 512 seeds at each of the first two replay budgets.
* The **V5 test** requires at least 52 non-ties, at least 80% wins among those non-ties, a one-sided 95% lower bound above 50% on that win share, and a one-sided 95% upper bound of at most 5% on losses among all seeds.
* Both tests require positive mean gains on each new family and a strictly positive lower endpoint for the joint paired 95% interval. Expand **How do ties affect the verdict?** for each requirement and the additional promotion checks.

A high win share among a few non-ties can coexist with a low overall win rate. Compare the counts alongside the percentage. With no non-ties the conditional win share is undefined. The [protocol](../PROTOCOL-v5.md) specifies the decisions.

**Seed wins and pair wins differ.** In Lean at one replay, Targeted won the aggregate comparison on every seed. On 15 of them, each method also solved at least one pair the other missed. Select the shortcut below the verdict to inspect these seeds. The first, 30002, has a Matched-only Braid pair with an error at tick 20 and a Targeted-only Braid pair with an error at tick 63. The displayed tick numbers start at one.

## Separate the predictor from the questions

The main comparison changes the predictor and question policy together. **Explore Entropy** keeps the new predictor, program weights and question pool. Entropy chooses by weighted Gini disagreement. Targeted looks ahead over two answers. This diagnostic tests whether the planning criterion adds anything in that setting.

**Refit** uses the Matched questions with the new predictor. **Steer** uses the Targeted questions with the V4 predictor. Select either in **All methods** and inspect the purchased questions. The ten earlier families, terminal score and later replay budgets are additional diagnostics. None changes the fixed decision.

## Trace a seed

1. Select a method, metric and budget. The four budget cards always summarize every seed. **Both final answers correct** ignores intermediate errors. **Exact on every input** compares exactness flags and disables the family selector.
2. In **From one replay to two**, read across a row for outcomes after the second replay among seeds with the same first-replay outcome. Select a cell to inspect those seeds at the current budget. The matrix always compares the first two budgets for the chosen metric and method.
3. Select an exactness group to see both exact, only one exact or neither exact. This filter replaces the matrix filter. The seed dropdown can also show ties with an inexact model. Use arrow keys in the list or choose a training seed directly.
4. Inspect counts by family. The shaded rows contribute to the selected score. For exactness, the family breakdown still shows the finite clean-pair counts for context. Expand **Purchased questions** to see both sequences and terminal replies in order.
5. For the fixed Matched comparison at one or two replays, available archive links open the first primary pair where only the named method remains clean. The lab pauses at the first error. A shortest example is a separate search across controller behavior. Neither action changes the stream scores.
6. **Try these models in Live lab** runs fresh histories with the chosen models. Switching between Standard and Lean starts a new stream. Lean has no Weighted or Predictive arm, so those switches explicitly select Matched. Replay JSON must match the campaign receipt, panel and controller bytes.

## Export and verify

| File | Contents |
| --- | --- |
| Panel scores CSV | Every training seed, budget, method and family in the active panel. Divide `complete` or `successes` by `groups` for the clean or terminal rate. The exactness flag repeats across families. |
| Visible seeds CSV | The active subset with score fractions, gains in pp, outcomes at one and two replays and exactness for both controllers. |
| Questions CSV | The current seed’s additional paid labels in purchase order, including both terminal answers. The common initial questions precede these rows. |

The footer shows the receipt digest. With Python Playwright and Chromium installed, run `python tools/check_pinpoint.py` to verify both panels offline. The default check compares counts, decisions, controller IDs and exactness against the sealed V5 run when it is present. Use `--demo PATH` for an extracted demo folder.
