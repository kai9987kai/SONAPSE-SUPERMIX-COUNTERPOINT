# Reading the V6 results

Open [Horizon](../demo/horizon.html) directly or visit the [local dashboard](http://127.0.0.1:8794/horizon.html). Keep the demo folder intact. The dashboard shares its filters with [V5](../demo/pinpoint.html). The V6 controller library loads only in Live lab.

## Compare the first two replays

Each card shows the gain in percentage points for Targeted over Entropy. The methods use the same whole-program predictor, prior, menu, training seed and starting answers within a panel. Entropy greedily reduces weighted Gini impurity. Targeted plans through the next answers to distinguish the most probable programs. Replay one adds two terminal answers. Replay two brings the total to four extra answers.

| Panel | Starting labels | What changes |
| --- | ---: | --- |
| [Calibration](../demo/horizon.html#calibration) | 81 | Separate setup inputs and nine starting device questions with familiar bindings. |
| [Shuffled](../demo/horizon.html#shuffled) | 81 | Four command bindings can change with the training seed. The setup inputs remain fixed. |
| [Cold](../demo/horizon.html#cold) | 72 | Same permutation as Shuffled, with no starting device questions. |
| [Standard](../demo/horizon.html#standard) | 153 | V5 screen with all shared labels. |
| [Lean](../demo/horizon.html#lean) | 99 | V5 screen with 54 fewer shared labels. |

Choose a card to change panels. The same training seeds and test pairs recur across panels. Read them separately. The [protocol](../PROTOCOL-v6.md) requires consistency at both budgets in Calibration and Shuffled to establish robustness to command reassignment. A universal claim requires all five panels. The controls Peak and Previous probe how much of the gain comes from planning.

Every method faces the same [four new task families](v6-cohort.md) in the headline score. Every action in **both** histories must be correct for a clean pair. An exact controller also agrees with the reference on every possible input from reset. Sample scores alone cannot prove exactness.

Wins, ties and losses compare clean-pair totals for one seed. The counts below each interval show individual seed–pair outcomes solved by one method alone. A strict win on a seed can include losses on individual pairs. Expand **How do ties affect the verdict?** for the criteria and bounds. A tied seed never counts as a win. Each family chart uses zero at its center and the same scale within its panel. Select a family to filter the lower section, which can also show all 14 earlier families.

## Inspect a disagreement

1. Select a win or loss count, or choose a cell of **From one replay to two**. The seed list starts at the lowest gain. Up and down arrow keys move between rows.
2. **Programs still possible** shows the shared initial count and surviving candidates after each of the first four paid answers. A smaller set need not imply a more accurate controller. **Compare questions** opens the ordered transcript for both methods. Each shaded row marks a different question in that position.
3. Calibration, Shuffled and Cold show one command in brackets. Only this token uses the device binding. The surrounding setup and readout events have fixed meanings. The viewer reveals the seed’s binding after training for inspection. Controllers and test histories in Live lab use canonical event names.
4. For the fixed Targeted vs Entropy comparison, select **Every action correct**, **Four new families** and budget 1 or 2. A link appears for each available direction of disagreement. It opens the first recorded pair in that direction at the first error. Ticks and pair numbers in the viewer start at one. Imported or archived pairs leave continuous stream statistics unchanged.
5. **Try these models in Live lab** starts a separate generated stream. Use **Open pair JSON** to load a matching V6 export. The loader checks the campaign receipt, panel and all controller bytes. Choose **Switch to** to cycle through the other panels while retaining seed, budget and comparator.

## Simulate four answers

[Choose a command assignment](../demo/decisions.html) to inspect how the Cold policies behave on the 24 highest-weight programs. The star identifies the actual assignment for seed 40001. All other rows replace the simulated device while holding the seed and initial evidence fixed. The two marks show whether Targeted and Entropy inferred that assignment at the selected budget. Choose **Next disagreement** to jump to a case recovered by only one method.

Each question shows the surviving leaders out of 24 and the full candidate count out of 840. A policy can pick the right assignment while several leaders still agree. The first compatible leader in the fixed ordering resolves ties. These conditional simulations supply no additional benchmark observations. Run `python -B tools/check_decisions.py` to compare all 96 displayed method paths with the local simulation.

## Download and verify

**Panel scores CSV** lists each seed, budget, method and family with clean and terminal counts. **Visible seeds CSV** includes score fractions, gains and outcomes at both low budgets. **Questions CSV** covers additional paid questions and candidate counts before and after each answer.

To include the initial shared questions, export a case from the repository root into a fresh directory.

~~~sh
python -m tools.horizon_export --panel shuffled --seed 40001 --budget 1 --peer entropy --cell mirror --pair 1 --out build/horizon-example
~~~

This writes two CPT1 tables, a replayable pair and a question CSV. The raw input column retains the original tokens. In device panels, `annotated_input` brackets the device command, `device_tick` gives its one-based position and `canonical_binding` identifies its effect. The first 72 anchor questions have no device command. Use `--cell primary --find win` or `--cell primary --find loss` in place of `--cell mirror --pair 1` to extract the first disagreement of that kind for the selected seed. An unavailable direction produces an explicit error.

With Python Playwright and Chromium installed, run `python -B tools/check_horizon.py` to check the offline interface against the local campaign. Pass `--demo PATH` to test a separate demo directory. The check covers score exports, candidate counts, seed transitions, archived links, live replay exports and invalid imports on multiple panels.
