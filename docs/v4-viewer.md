# Reading the V4 replay comparison

Open [Low-budget replay](../demo/focus.html) directly from the demo folder. It works offline. Keep the data and model scripts beside the page.

## Read the fixed comparisons first

The two dark panels compare **Targeted** with **Weighted** using identical training seeds and test pairs at 4 and 8 replays. The first percentage belongs to Targeted. The gain is Targeted minus Weighted in percentage points (pp). Each seed faces 3,072 pairs in each of four equally weighted families, or 12,288 primary pairs. A clean pair requires every action in both histories to match the reference. Equal totals count as a tie even when methods solve different pairs.

Expand **Why this verdict?** to see the required comparisons against Weighted and Predictive and the additional promotion checks. The strongest comparator was selected on familiar validation cases. These decisions stay fixed when exploring other budgets and metrics. The [protocol](../PROTOCOL-v4.md) describes the selection and thresholds.

**Explore Matched** isolates the question policy. Targeted and Matched have the same 94 candidate transformations per event, weights and deployment fit. Targeted prioritizes reducing expected next-state errors. Matched maximizes weighted disagreement. Comparing Targeted to Weighted also changes the predictor. Refit uses the original Weighted questions with the joint predictor. Any advantage over Weighted alone leaves the contribution of the question policy unresolved.

## Investigate a loss

1. Select a method, task and score. **Every action correct** uses clean pairs. **Both final answers correct** can hide earlier errors. **Exact on every input** counts training seeds whose controller matches the reference for every possible history. This last diagnostic uses a finite-state comparison and ignores task filters.
2. Switch between **Gain in pp** and **Pass rates**. The chart uses equally spaced snapshots along the same training path. Each replay buys two terminal answers beyond the initial 153. The signed values below the points are gains. The counts marked L show how many seeds lost, even at a budget with a positive average gain.
3. Select a loss count or choose **Losses** under **Inspect the seeds**. Tick **Include every budget** to see the full list for the chosen score and comparator. A seed may appear more than once. Rows are sorted from worst gain to best. Select a row or use the arrow keys to inspect it. The seed selector can also access seeds outside the filter.
4. Read the per-task counts. The four new tasks are [Relay, Rearm, Recovery and Masked](v4-cohort.md). The six earlier families are separate diagnostics. The exactness statement considers every possible input. A perfect score on a finite test alone cannot establish that result.
5. Expand **Paid questions** to compare the actual purchased probes in order. Label 154 is the first additional answer. The shared prefix counts consecutive identical questions before the first difference. The difference count compares matching positions, so two questions asked in opposite orders can produce two differences. Filter to differing positions or save the complete selected sequence.
6. **Try these models in Live lab** starts a fresh stream using the selected controllers. The example link searches for a shortest distinguishing history. Such a history can differ from the archived test cases. Live scores stay separate. Replay JSON binds the V4 campaign receipt and controller bytes.

**Compare all recorded 95% intervals** shows the complete-pair statistics for 1, 2, 4 and 8 replays. The three intervals separately resample paired histories, training seeds or both. Only the two original comparators at 4 and 8 replays determine consistency. The remaining comparisons are exploratory. See [uncertainty calculations](v4-stats.md).

## Downloads

| CSV | Scope | Interpretation |
| --- | --- | --- |
| All scores | Every seed, budget, method and family | Divide `complete` or `successes` by `groups` for the clean-pair or terminal rate. The `exact` flag repeats across families for each controller. |
| Losses | Every budget for the selected comparator, task and score | Each row has lower Targeted performance. Subtract `baseline` from `targeted` and divide by `denominator` to obtain the fractional difference. Exact comparisons use a denominator of one. |
| Questions | Selected seed, budget and peer | Each row preserves both question sequences and terminal labels at one paid position. The export includes equal positions even if the on-screen filter hides them. |

Use **Replay a recorded mistake** to open the archived [Recovery](../demo/live.html?archive=recovery#v4=20003,1,matched), [Masked](../demo/live.html?archive=masked#v4=20030,1,matched) or [Relay](../demo/live.html?archive=relay#v4=20003,4,weighted) example. Each link checks the selected models and campaign receipt and pauses at the first error. Returning to the continuous stream leaves the archived pair out of its statistics.

Filenames include the first ten characters of the campaign receipt digest. Use `python tools/check_focus.py` with Playwright Chromium installed to check the explorer, downloads and V4 replay handoff with browser networking disabled. Pass `--demo PATH` to check an extracted demo. From a checkout with a sealed V4 run, the default check also compares the exported counts and equivalence flags with the archived results.
