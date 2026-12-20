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

Two complete exports are included. In [Parcel 129](examples/v11/paired/parcel-129/record.json) Guarded misses an inspection. In [Phantom 32768](examples/v11/paired/phantom-32768/record.json) Pooled and Local fail at the same step. Each folder has a `steps.csv` file with both versions of the job, the recorded purchase prefix and setup, and three scoring tables. Reopen `original.json` and `inspected.json` in the separate demo using the matched Live page named in the record. The full project also has a reader for extracting other cases.

The [separate follow-up](PROTOCOL-pooled.md) uses 65,536 new seeds. Look for Pooled on the original job, then Targeted with both inspections. Keep the same buyer across both conditions with `--buyer`. The [paired effects](docs/pooled/effects.csv) give the gain with checks minus the gain without them. Positive means adding the checks favored the buyer relative to the comparator. [All 256 contrasts](docs/pooled/comparisons.csv) include failed criteria.

~~~sh
python -B -S -m tools.pooled_summary
python -B -S -m tools.pooled_summary --peer local
python -B -S -m tools.pooled_summary --buyer targeted
python -B -S -m tools.pooled_summary --buyer pooled
python -B -S -m tools.pooled_summary --overlap
python -B -S -m tools.pooled_summary --json
python -B -S -m tools.pooled_certificates
python -B -S -m tools.pooled_sensitivity
~~~

[Follow-up results](docs/pooled/results.md) show which conditions passed. The optional `--overlap` groups all scores of one device before counting it. *Only wins* allows ties and requires at least one win, *Only losses* is the converse and *Both* means at least one win and one loss. *Won every* is already included under *Only wins*. Each schedule has two tests per job length or four when combined. `--json --overlap` includes all five buyers against both comparators.

## How much could the buyer change?

The [standalone certificate checker](tools/pooled_certificates.py) takes the archived controls and all four public placements per menu as inputs. It checks the public orientation order using the menu seeds and derives each probe response from the saved reference controller. It then enumerates nested deployment maps, verifies the integer upper bounds for both studies and checks the two original Pulse limits without exact or earlier-checkpoint restrictions. No optimization software is needed. The full audits separately reconstruct Guarded and Local and verify their inputs. These conditional calculations assume equally likely placements. They do not replace any experimental result.

The [installation check](docs/pooled-sensitivity.md) counts the fewest permitted orientation changes that can reverse a family gain, a frequency requirement or an overall mean. Both methods receive the new answers. The job sample and number of devices stay fixed. It does not rerun the confidence interval.

## How much inspection is needed?

Use the same fraction of jobs with two checks in every family. The remaining jobs have none. These commands read a report, compare a second buyer and recalculate the whole [sensitivity analysis](docs/pooled-mixture-plan.md) from the stored joint draws, respectively.

~~~sh
python -B -S -m tools.pooled_mixture --rate 85 --peer both
python -B -S -m tools.pooled_mixture --rate 0 --buyer pooled --peer guarded
python -B -S -m tools.pooled_mixture --verify
~~~

In this output *met* means that five family and device thresholds hold and the lower edge of the shared empirical band for the mean is positive. A round bracket excludes the displayed endpoint. A square bracket includes it. For exact rational boundaries use [mixtures.json](docs/pooled/mixtures.json). This additional check leaves all registered verdicts in place.

The command `python -B -S -m tools.pooled_rate_bound` independently checks the [conditional limits](docs/pooled/results.md#could-another-buyer-need-fewer-inspections) using integer arithmetic and the reference controller. The first two numbers in each row exclude rates from zero **through that many parts per thousand**, first for a buyer given the exact rate, then for one that must also satisfy the conditions at 100%. `None` means that this search excluded no initial interval. The last range gives Targeted's result under the same equal weighting of installations. It is distinct from the observed-device analysis above.

## What the reader checks

The summary checks file hashes against the archived receipt. Give it `--sha256` with a trusted copy of the receipt digest for a specific experiment. It checks each candidate's and comparator's per-seed program IDs against the complete-pair counts, reconstructs both accuracies, all four family gaps and the counts of wins, ties and losses. It reads the confidence bounds from the study and reapplies the consistency rule. The ZIP builder repeats these checks in a fresh directory for 272 V11 comparisons with Guarded and Local and all 256 follow-up contrasts. The two studies have different receipts.

The compact copy includes the registered setup, policy file, report tables, all program assignments, controller bank, diagnostics, receipts, examples, saved intervals and decisions. The [example index](examples/v11/replays/README.md) shows the first qualifying wins and losses. Each example contains a pair, question log, action trace and the controller files.

The full project includes every training checkpoint, case history, outcome, verification tool and the viewer. Use that copy for replaying all acquisitions, regenerating cases and confidence intervals, auditing the evidence index or opening links to source, prior editions or the browser lab. The demo ZIP also provides an offline viewer. A digest checks equality with a particular file. It provides no independent guarantee of who generated that file.
