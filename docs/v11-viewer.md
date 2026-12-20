# Follow one device through the replay budget

Open [Targeted vs Guarded](../demo/sentinel.html) in a current browser. The demo reads local data and runs without a network connection. If the browser disallows loading adjacent files, run `python -B -m http.server 8794 --bind 127.0.0.1 --directory demo` in the project directory and use [the local page](http://127.0.0.1:8794/sentinel.html).

## Read the experiment

1. **Select a cell** in one of the two grids. The number is a gain in percentage points. The check or cross is the decision under the entire consistency rule. A positive mean alone can miss. The primary schedules are Pulse and Blackout.
2. **Identify the job and forecast.** Targeted expects two inspections. Standard expects none. The long and short suites include the inspections. Two jobs and One job draw fresh V10 and V9 cases. Changing the forecast while keeping the same task shows the cost of a wrong workload assumption. There are fewer registered comparisons under a mismatch.
3. **Inspect uncertainty.** The main bar counts seed wins, ties and losses. Expand the six conditions to see exactly what passed. For Guarded and Local on the primary schedules, expand “Did both halves agree?” for two disjoint tests with different seeds and cases. Their extra bootstrap intervals are separate from the official decision.
4. **Follow a seed.** The default is the first device whose total changes, or the first device if all tie. Use Next win, Next loss or Next tie, or type a seed. Turn on “Keep this seed when comparing” to carry it across schedules, budgets and controls. The four values in its row use that one device. The bottom budget table averages across all devices. Copy link preserves the selection.
5. **Inspect the purchases.** The expandable log shows the terminal answer and remaining hypotheses on each arm's own branch. The device command appears in bold. There are two entries for one replay and four for two. This section loads compressed logs on demand. A browser without gzip decompression can still use the other controls or the export command below.
6. **Compare individual pairs.** A seed can win the workload yet lose on some histories. Open “Inspect this pair” under either method to pause at the first wrong action. [Prepared examples](../examples/v11/replays/README.md) include both directions whenever present. The displayed tick starts at one. One history can fail before its partner.

## Estimate a different inspection frequency

For a long or short workload expand **What if only some jobs include inspections?** The first slider sets the fraction with at least one check. The second sets the fraction of those jobs with a second check. For example, 60% and 25% assign 40% of the weight to no checks, 45% to one and 15% to two. **Mix CSV** saves that comparison and the three endpoints. **Copy link** preserves the two slider values while this section is open.

The tool uses the original programs and the same delayed jobs throughout. Deleting checks cannot spoil a prior pass because RESET separates the components. For one check keep the first. The same weights apply to all seeds. Calculate each seed’s weighted number of complete pairs, then count positive, zero and negative differences. Averaging separate win counts would give a different answer. The calculation is exact for this hypothetical mix of the observed jobs. It gives no new interval or consistency decision. The two-check endpoint must reproduce the published result. The no-check endpoint is an ablation of these jobs. The separate One job and Two jobs options use different independent samples.

## Practice separately

“Run continuously” opens [Live](../demo/live.html) with the selected V11 seed, schedule, forecast and comparator. Use **Run** to start. **Finish pair** scores the current stream item. **Pause on first error** stops on the failing tick. Click any tick to inspect each controller's memory and answer. Inspecting an archived or imported example leaves stream scores unchanged. Use **Back to stream** to return.

Checked writes is a short independent practice stream. It generates two checks and a new cue pair. The archived benchmark uses longer, separately generated jobs. V11 accepts up to 279 ticks. The earlier editions keep their previous limit. The default unversioned Live page still uses V2.

## Export and verify a chosen case

The seed download is a summary with links to examples. The all-seed CSV contains the complete counts, two program IDs and the signed gain for every seed. Controller downloads are in the benchmark's canonical scoring order. Use [a prepared plan](../READ-PLANS.md) to export in device order.

To recover an arbitrary archived pair, run from the repository root with NumPy. This example takes the first inspected case on the first seed.

~~~sh
python -B -m tools.sentinel_case --seed 401001 --panel pulse --budget 1 --suite long --number 557057 --out build/my-dispatch
~~~

* Use `--suite long`, `short`, `double`, `single`, a specific family name, or `all`. A suite picks the matched forecast by default. Set `--workload inspected` or `--workload standard` explicitly for an alternative.
* Set `--peer` to another buyer such as `guarded`, `balanced`, `local`, `mean` or `random`. Use `--peer inspected` to compare Standard with the inspected Targeted path. Use `--budget 1`, `2`, `4` or `8`.
* Instead of a global `--number`, choose `--outcome win`, `loss`, `tie`, `both`, `neither` or `any`, optionally with `--ordinal 2` for the second matching pair. A pair tie means both pass or both fail. A seed tie means equal totals across the suite. The tool refuses a missing example and a pre-existing output directory.
* Open the printed Live path in the same demo and import `pair.json`. The browser checks the edition, receipt, workload, schedule and program bytes. It recomputes the actions. The other files are `inspection.json` with checksums, `questions.csv` with charged calls and port bindings, `trace.csv` with after-states and correctness at each tick, and the three CPT1 files. The command verifies the selected archive files against their receipt. A full archive audit is [separate](../REPRODUCE.md).

In Live's serialized format the candidate occupies the `targeted` slot. With the standard forecast the candidate label is Standard and the challenger `inspected` refers to the inspected Targeted path. The accompanying inspection record and controller filenames use the actual experiment names.
