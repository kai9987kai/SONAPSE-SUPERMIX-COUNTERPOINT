# Reading the V3 replay comparison

Open [Replay consistency](../demo/frontier.html) directly in a browser. Keep the demo folder intact. It reads the archived counts from the adjacent `frontier-data.js` and needs no server.

## Start with the fixed result

At the primary budget of 16 replays, **Targeted** and **Predictive** face the same held-out histories. A clean pair requires every action to be correct on both histories. One wrong intermediate query loses that pair even when both final answers are correct.

Each training seed sees 2,048 pairs in each of three equally weighted tasks, chain, interruption and transfer. The display compares the two integer totals per seed before rounding. Wins, ties and losses refer to **seeds**. A tie means identical clean-pair totals, even if the two methods solved different pairs. The average gain is the difference in clean-pair rates in percentage points (pp).

The three intervals show what changes when resampling pairs, training seeds or both together. The joint interval captures uncertainty from both sources. The same layouts are reused across seeds. Treating every seed and pair combination as independent would ignore this shared structure. See [paired uncertainty](v3-statistics.md).

Expand **View consistency and promotion requirements** for the two separate consistency checks and the stricter promotion conditions. Predictive is the original V2 baseline. Random draws from the same individual question pool as V3 Targeted. The validation winner was chosen on familiar cases before the held-out comparison. Cascade is a separate challenge with three active edits. It contributes no points to the primary score. See [paired histories](v3-cases.md).

## Investigate a reversal

1. Select a comparator, task and score. **Both final answers correct** reveals cases where terminal accuracy can hide earlier mistakes.
2. Choose a replay budget. Each replay costs two labels. The four budget cards summarize all training seeds at the selected settings.
3. Choose **Budget reversals** to find seeds with at least one strict win and one strict loss. Ties alone never qualify. The seed filter only affects the matrix and inspector. The fixed result, budget cards and method ranking retain all seeds.
4. Select a matrix cell. Use the arrow keys to move across seeds and budgets. The low, median and high gains below the matrix use its visible subset at the chosen budget. Select either endpoint to inspect that seed. The inspector lists pair counts by task and shades the tasks included in the selected score. Choosing a different budget in the matrix from a win, tie or loss subset clears that subset so the selected seed stays visible.
5. Choose **Run these models in Live lab** for a fresh stream with the selected training seed, budget and comparator. The lab maintains its own scores. Its pairs have no effect on the archived result.

The method ranking and other budgets support exploration. Searching for favorable combinations does not establish a new preregistered result. Use **Reset filters** to restore the primary comparison.

## Reuse the counts

**Download all scores CSV** exports all combinations regardless of active filters. The filename includes the first ten characters of the receipt digest shown at the foot of the page.

| Column | Meaning |
| --- | --- |
| `seed` | Training seed |
| `replays` | Replay budget |
| `method` | Method key used in the campaign |
| `cell` | Task family |
| `groups` | Number of held-out history pairs |
| `complete` | Number of pairs with every action correct |
| `successes` | Number of pairs with both final answers correct |

For a seed and budget, sum `complete` over `chain`, `interrupt` and `transfer` for each method. Subtract the comparator count from Targeted's count and divide by the sum of `groups` for one method. Multiply by 100 to get the displayed gain in pp. The CSV supports count and rate checks. Recomputing the paired bootstrap also requires the individual pair outcomes.

To exercise the viewer with Python Playwright and Chromium installed, run `python tools/check_frontier.py` from the project root. The check runs with browser networking disabled, verifies the primary totals and filters, inspects model links and compares every CSV row with the offline bundle. Use `--demo PATH` to test another extracted demo directory.
