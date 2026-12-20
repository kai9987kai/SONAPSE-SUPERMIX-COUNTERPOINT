# Read the compact V11 evidence

Unzip the archive, open [the verdict](VERDICT-v11.md) and [the results tables](docs/v11/results.md). To recalculate the paired comparisons, open a terminal in the extracted folder with CPython 3.12. The commands use the standard library and run offline.

~~~sh
python -B -S -m tools.sentinel_summary
python -B -S -m tools.sentinel_summary --peer local
python -B -S -m tools.sentinel_summary --peer balanced --all
python -B -S -m tools.sentinel_summary --all --json
~~~

Look for **two** decisions. Targeted expects two inspections on the long and short jobs. Standard expects none on the independent double and single jobs. The same ten buyers also ran with every workload. See [contrasts](docs/v11/comparisons.csv) for the mismatched forecasts and [all budgets](docs/v11/curve.csv) for results at four and eight replays.

## Follow the same job on both sides

The [separate follow-up](PROTOCOL-pooled.md) uses 65,536 new seeds. Look for Pooled on the original job, then Targeted with both inspections. Keep the same buyer across both conditions with `--buyer`. The [paired effects](docs/pooled/effects.csv) give the gain with checks minus the gain without them. Positive means adding the checks favored the buyer relative to the comparator. [All 256 contrasts](docs/pooled/comparisons.csv) include failed criteria.

~~~sh
python -B -S -m tools.pooled_summary
python -B -S -m tools.pooled_summary --peer local
python -B -S -m tools.pooled_summary --buyer targeted
python -B -S -m tools.pooled_summary --buyer pooled
python -B -S -m tools.pooled_summary --json
~~~

## What the reader checks

The summary checks file hashes against the archived receipt. Give it `--sha256` with a trusted copy of the receipt digest for a specific experiment. It checks each candidate's and comparator's per-seed program IDs against the complete-pair counts, reconstructs both accuracies, all four family gaps and the counts of wins, ties and losses. It reads the confidence bounds from the study and reapplies the consistency rule. The ZIP builder repeats these checks in a fresh directory for 272 V11 comparisons with Guarded and Local and all 256 follow-up contrasts. The two studies have different receipts.

The compact copy includes the registered setup, policy file, report tables, all program assignments, controller bank, diagnostics, receipts, examples, saved intervals and decisions. The [example index](examples/v11/replays/README.md) shows the first qualifying wins and losses. Each example contains a pair, question log, action trace and the controller files.

The full project includes every training checkpoint, case history, outcome, verification tool and the viewer. Use that copy for replaying all acquisitions, regenerating cases and confidence intervals, auditing the evidence index or opening links to source, prior editions or the browser lab. The demo ZIP also provides an offline viewer. A digest checks equality with a particular file. It provides no independent guarantee of who generated that file.
