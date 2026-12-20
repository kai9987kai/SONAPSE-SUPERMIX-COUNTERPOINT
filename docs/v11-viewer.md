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

## Follow the same job with and without inspections

Open [Matched jobs](../demo/paired.html) for the separate, larger study. It uses **65,536 different devices**. The two panels always hold the seed set, questions and controller bytes fixed. The active buyer applies to both sides. Pooled trained for jobs without checks. Targeted trained for two checks. The headline cards use those registered roles and always show all eight conditions. Clicking a card selects that buyer and Guarded in the grids. The other comparisons can help explain a result.

* **What changed?** The two rows for one condition give the absolute complete-pair rates, gains, intervals and missed conditions. The change in the gap is the checked gain minus the original gain. Both methods can lose correct cases while one gains ground. The shared resamples keep both versions together. All conditions CSV saves 80 such comparisons with the transition counts.
* **How often are jobs checked?** Expand the inspection slider for a fixed schedule, budget, comparator and job length. A 60% setting scores every family using 40% weight on the uninspected version and 60% on both checks. This study has no one-check arm. Each buyer's last column shows where the four observed family gains are all strictly positive. Those ranges intersect four linear inequalities and exclude endpoints that give exactly zero. The display rounds percentages. The ranges say nothing about the other five consistency criteria.
* **Which devices changed?** In the first table rows are seed-level wins, ties and losses without inspections. Columns describe those same devices with both checks. Choose a populated cell to move among its seeds. The seed download lists every device, program ID and complete count on both tasks. A seed can tie on a suite despite disagreeing on individual examples.
* **Which questions mattered?** Open “Inspect the paid questions and replay a matched job”. The terminal answer and surviving hypothesis count come from each buyer's own log. The physical device command is bold. The compressed file loads on demand. With no gzip stream support the question log is unavailable, but the case controls still work.
* **Which job failed?** The second table counts individual pairs for these two controllers in one chosen family. A controller can fail the original, lose a pass to an inspection or pass both versions. A new pass is impossible because RESET isolates each segment. Each nonempty count opens the **first pair in archive order** in that cell. An example illustrates a pattern. Its frequency is the count in the table.
* **Step through it.** Use the slider, previous or next tick, or First error. Switch between the checked and original job to keep the same surviving event in view. If a removed tick was selected, the view moves to the first event of the final job. Both traces CSV includes both histories, versions, action names and before/after states for all three programs. The displayed pair number is one-based. The CSV gives the zero-based archive index. Copy link preserves the selected job, outcome cell, version and tick while the panel is open.

The matched case reader uses [the Live machine](../demo/live-engine.js) to execute each deployed CPT1 and reference. It has no contact with a planner or an installed device. The [example index](pooled/traces.json) records the number checked against saved inputs, first errors and final answers. Live practice remains a separate stream.

### Follow a device across both budgets

Open [device 801013](../demo/paired.html?buyer=targeted&peer=guarded&panel=pulse&length=single&budget=2&seed=801013&profile=1#profiles). Under **Did the same devices improve at both budgets?**, each side partitions all 65,536 devices into four groups. A device with at least one win and no loss is counted once under *Won, never lost*, even with ties. The eight rows show the buyer's complete pairs minus the comparator's count for that device. Each gap uses 131,072 pairs. Pulse on a single job with two checks goes from −1,975 at one replay to +3,481 at two on this device.

Select a group count to cycle through its devices. Choose a row to keep that device while changing the schedule, budget and job length above. Use **Keep this seed when comparing** for later switches in the main filters. **Device gaps CSV** exports all 16 signed differences per device for the buyer and comparator. It keeps the original and checked columns together. The counts are descriptive. Each registered comparison still has its own thresholds.

### Compare all eight conditions at one rate

Open [Pulse at 97%](../demo/paired.html?buyer=targeted&peer=guarded&panel=pulse&length=single&budget=2&seed=801013&rate=97#mixture) and take the inspection slider to 98%. A single family gain changes sign, letting Targeted meet the displayed requirements in the last of the eight comparisons with Guarded. Green counts conditions that satisfy five family and device thresholds and have a positive lower edge of the common band. A purple segment would mark additional conditions meeting only the first five. On this sample the two counts always agree. The thin line marks the current percentage. **All rates CSV** saves 101 rates for each buyer against Guarded, Local and both together. Changing the selected device only changes the example. Expand **See all eight conditions and reasons for misses** to find the smallest family gain, wins, ties and losses for each comparison. Choose a row to inspect that condition while retaining your seed and inspection frequency. **Eight rows CSV** exports that table with unrounded gains in percentage points.

The weights apply to each version of the same pair. The [method](pooled-mixture-plan.md) checks every exact crossing of a device score, family gain or lower band edge. A rate of 85% assigns 85% of that pair's weight to two inspections and 15% to no inspections. No jobs are sampled again. The graph summarizes the same installations across both schedules, budgets and job lengths. Its band measures spread in the registered draws. The official gate uses the original pointwise interval.

### Take the follow-up device into Live

Use **Run this device in Live** in [Matched jobs](../demo/paired.html) for a continuous stream with the same deployed programs. Choose any of the five buyers, either control, either schedule and one or two replays. Practice starts with the selected device. Targeted and Mean default to checked writes. Others default to the mixed practice stream. You can change the scenario, pause on the first error or repeat the stream. Practice examples have a separate generator and rolling score. No study case is added to it.

For a specific job, expand **Inspect the paid questions and replay a matched job**. Select the version and tick. Choose **Open this tick in Live**. For example, on [device 801005, tick 130](../demo/live.html?study=paired&buyer=targeted&length=double&archive=paired&inspect=parcel&pattern=7&checks=2&tick=130#v11=801005,2,guarded,pulse) Guarded misses the first inspection of pair 129 and Targeted succeeds. The same device and pair pass without checks. Use the controlled-comparison link in the footer to return to the matched job. Switching schedules starts a fresh practice stream.

Follow-up exports retain the study receipt, schedule and buyer. The Live format keeps the chosen buyer in the `targeted` table slot and identifies it in `workload`, for example `paired-pooled`. To reopen a saved pair choose the same buyer and schedule from Matched jobs, then import the JSON in Live. The reader validates the recorded device, budget, controller bytes and receipt before replay. The [transfer check](pooled/live.json) compared all 1,835,008 assignments with the archive and followed 160 sample transfers on both versions of the jobs.

### Open any of the 262,144 matched pairs

The browser includes 949 examples. In the full project, choose any seed from 801001 through 866536, an original family and a pair number from 1 through 32768. This example uses only the Python standard library.

~~~sh
python -B -S -m tools.pooled_case --seed 801005 --panel pulse --budget 2 --family parcel --pair 129 --out build/parcel-129
~~~

Use `parcel`, `switch`, `overwrite` or `blank` for two jobs. Choose `curtain`, `hinge`, `fuse` or `phantom` for a single job. Add `--panel blackout` in place of `--panel pulse` for the other schedule. Use `--budget 1` for the first two purchases. The defaults compare Targeted with Guarded. See `--help` for the full list.

Open the Live link in `record.json` relative to the project root, then use **Open pair JSON** for either `original.json` or `inspected.json`. The player starts at the first error, or the last tick if neither program missed. You can also read `steps.csv` one member at a time. Each row gives the input event, states before and after, and action for the reference and both programs. All displayed ticks start at 1. The file includes full histories even after a miss.

The record includes only the paid prefix for each buyer. Physical input numbers identify device sockets. Actions in the archived `setup.json` use the public reference channel. The three CPT1 files use the same canonical scoring coordinates as the Live histories. Use a [prepared plan](../READ-PLANS.md) for a physical deployment.

[Parcel 129](../examples/v11/paired/parcel-129/record.json) records the inspection that separated Targeted and Guarded. In [Phantom 32768](../examples/v11/paired/phantom-32768/record.json), Pooled and Local miss at tick 125 on the original and tick 9 after the checks are inserted. These individual outcomes do not determine the aggregate result.

For a byte comparison rerun the command with `--verify`. The tool checks each file it reads against the supplied study receipt. To pin the receipt too, give `--sha256` with a trusted digest. Use the [full verification commands](../REPRODUCE.md#extract-a-matched-case) to check both shipped exports and their Live traces.
