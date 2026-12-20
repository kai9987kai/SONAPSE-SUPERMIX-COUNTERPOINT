# How to check the V11 result

[Registration](../configs/freeze-v11.json) · [Study design](../PROTOCOL-v11.md) · [Commands](../REPRODUCE.md) · [Evidence index](v11/release.json)

## Full reruns

Both archived studies passed the registered verification commands. The [main study log](v11/verification.txt) and [matched study log](pooled/verification.txt) are captured output with LF line endings. The checks require regenerated values to match the sealed results, including the failed comparisons. They reuse exactly the original seeds and jobs and add no new statistical observations. The [reproduction instructions](../REPRODUCE.md) also give the commands for separate implementations of each check.

## Follow a result back to the device

1. Start with a row in [comparisons.csv](v11/comparisons.csv). Choose the workload, schedule, replay budget, buyer and comparator. The first four are the unit of a decision against one comparator. The outcome is a pair of full histories. Both must agree with the reference at every tick.
2. Read the two program indices for each seed in [ids.bin](../runs/v11/ids.bin). The byte array is ordered by seed, schedule, budget and buyer. Use the exact order in the [run header](../runs/v11/start.json). The program bytes are in [tables.bin](../runs/v11/tables.bin) in contiguous 476-byte records. Program zero is exact. The other 23 have [finite counterexamples](../runs/v11/products.json).
3. Use each program's four family counts in [scores.json.gz](../runs/v11/scores.json.gz) and compare totals on each seed. A changed program need not change its score. One favorable case need not give a favorable seed. A favorable seed need not meet the population test. The [compact reader](../tools/sentinel_summary.py) recomputes this sequence without the scientific Python stack.
4. To see a history, use [the example index](../examples/v11/replays/README.md) or extract the pair by number. In a sealed case block the two little-endian 16-bit values per member give the terminal action and the first error offset. Offset zero is the first tick. 65535 means every action was correct. The viewer numbers ticks from one.
5. To see why a question was asked, start from the common answers in the compressed seed checkpoint. The physical command order differs across devices. Only the planner's own paid answers enter its path. The scoring table is translated into common coordinates after deployment. The [field reader](../prepared_sentinel.py) returns the physical controller.

## What is checked independently

The [campaign verifier](../sentinel/campaign.py) repeats the original pipeline. It compares checkpoints, tables, validation choices, regenerated inputs, error positions, scores, intervals and decisions. A separate [auditor](../tools/audit_sentinel.py) checks the chronology and file digests, reconstructs the hypotheses and [question trees](../tools/sentinel_wiring.py), and derives every deployed program. It recomputes the grouped outcome statistics and the decisions. The auditor uses SciPy's inverse beta function for the binomial bounds. The registered gate inverts binomial tail probabilities directly.

The [continuity check](v11/continuity.json) supplies saved answers to the actual V9 and V10 selectors. It requires the same ordered probes and deployed tables on the overlapping schedules. The [portable reader check](v11/field.json) regenerates plans from the setup alone. It follows recorded paths on nine supported schedules and every public orientation on the six timed schedules. Hypothetical placements reuse the same menus. They contribute no additional observed seeds. The [Live regression](v11/legacy.json) compares the extended JavaScript engine with a byte-pinned V10 copy. Practice and archive checks have separate counts.

## Histories, execution and sampling

[The input audit](v11/inputs.json) parses job grammar and check order without invoking the V11 generator. It compares fingerprints of full histories and constituent jobs with earlier archives. Public inspection fragments deliberately recur. [Component replay](v11/parts.json) reconstructs the terminal answers and the start of each failure by composing the predecessor, checks and delayed job. It also stores joint no-check outcomes for the [script transfer test](v11-transfer-plan.md).

The [native checker](../tools/native_sentinel.py) reads precisely the same CPT1 bytes as the Python and browser readers. It checks the next state and action at each tick, RESET at history boundaries, the remapped input encoding, the first wrong action and all per-family counts. Fresh-process checkpoint tests also cover a boundary inside a long job. Both binaries run on the same Windows host. They check portability on that machine.

Each training seed reuses a program from a small catalogue. Each program faces the same paired histories. Bootstrap samples draw seeds and complete job pairs separately and retain every multiplicity. The full-sample gate uses the registered 2,000 draws. The [additional analysis](v11-diagnostic-plan.md) uses 20,000 draws with disjoint seed and job halves and a separate simultaneous lower-bound sensitivity check. An upper bound over [possible assignments](v11-planning.md#independent-check-of-the-opportunity-bound) has different assumptions from either bootstrap.

All files here describe a local synthetic experiment. Hashes link the released files and check for changes. They cannot establish a third-party replication or validity on another domain.

## Main study coverage

| Check | What the independent implementation matched |
|---|---|
| [Prepared plans](v11/field.json) | All 147,456 plans on nine supported schedules, 589,824 installed tables and 1,572,864 hypothetical tables on the six timed schedules. The check visited 2,746,821 hypothetical answer prefixes. |
| [Earlier selectors](v11/continuity.json) | Reused V9 on Pulse and Blackout and V10 on all 15 overlapping schedules. All 28,573,696 paid questions and 7,143,424 deployed controllers matched the original implementations. |
| [Physical acquisitions](v11/audit.json) | All 44,564,480 device questions, 11,141,120 deployed controllers, 2,040 paired comparisons and 6,120 intervals. There were zero unknown decision contexts. |
| [Input grammar](v11/inputs.json) | 3,678,208 distinct histories and constituent jobs across the new inputs including validation, with 2,017,024 earlier entries for comparison. The two practice corpora begin with RESET and all evaluation histories and constituent jobs begin differently. |
| [Component counts](v11/parts.json) | 25,165,824 individual member outcomes, including terminal actions and first faults, over 24 programs and 524,288 inspected pairs. |
| [Browser data](v11/browser.json) | Every deployed ID, all early purchase logs, 96 replication comparisons, 1,020 mixtures, 140 case links, 26 imports and 512 practice pairs. |
| [ARM64](../runs/v11-arm64.json) and [x64](../runs/v11-x64.json) | The same 21 traces including validation. Each build checked 17,221,675,968 state and action steps, of which 17,197,689,792 were evaluation including boundary resets. Each resumed 48 times in a fresh process. |
| [Archived Live compatibility](v11/legacy.json) | V2 through V10 retained the same playback over 55,144 archived and 1,416 practice pairs, with 8,901,048 pair ticks. |

A history is a sequence of input events. An inspected two-job history contains a preceding job, two short checks and its final job. Distinct history and component counts therefore exceed the number of full histories. Public register checks are designed to recur.

## Matched follow-up

Use the [follow-up receipt](../runs/pooled/receipt.json) separately. The [training ledger](../runs/pooled/training.json) assigns IDs by device, panel, replay budget and buyer. To inspect a purchase, find the 256-device block containing that seed in [answers](../runs/pooled/answers). Within the block the schedule and buyer vary inside each device. One 26-byte record preserves all four purchases and both deployments. The [protocol](../PROTOCOL-pooled.md) defines the record fields. The [job ledger](../runs/pooled/jobs.json) identifies each matched pair by original family, checked family and common zero-based offset. Each archived case file has two unsigned 16-bit values per member for each of the 24 controllers, ordered by controller, position and member.

The [independent follow-up reader](../tools/audit_pooled.py) checks setup and freeze digests before processing a device. The [statistics code](../tools/pooled_statistics.py) reconstructs complete pairs from first errors, resamples the original and inspected outcomes together and recomputes the exact binomial bounds by tail inversion. The [stability sensitivity](pooled-stability-plan.md) asks which controllers would still rank higher if the paired jobs and devices were sampled again. Its counts do not replace any registered interval. The [placement calculation](../tools/pooled_opportunity.py) uses study scores only to diagnose limits on possible buyers. It supplies no plan to a device.

### Matched study coverage

| Check | What the independent implementation matched |
|---|---|
| [Prepared Pooled plans](pooled/field.json) | 131,072 plans, 1,881,039 answer prefixes and 262,144 recorded deployments. The hypothetical orientation check covered 1,048,576 tables. |
| [Buyers](pooled/buyers.json) | 3,670,016 paid questions, 1,835,008 deployments and 1,048,576 exact-result protections. All observed public menus were listed. |
| [Inputs](pooled/jobs.json) | 262,144 original pairs and their 262,144 inspected versions, including the shared jobs, crossing order and 1,441,792 distinct new histories and constituents checked against 6,274,816 earlier entries. |
| [Statistics](pooled/intervals.json) | 256 contrasts, with all 20,000 shared draws, exact win and loss limits and gate decisions. The 178 distinct device profiles preserve the multiplicity of each assignment. |
| [ARM64](pooled/arm64.json) and [x64](pooled/x64.json) | The same traces on both input encodings for all 24 programs. Each binary checked 9,966,166,272 state steps and 96 fresh-process resumes. |
| [Browser](pooled/traces.json) and [Live](pooled/live.json) | All assignments, questions and 4,608 outcome matrices, with 91,104 replays of 949 examples, 160 Live transfers and 560 practice pairs. |
| [Inspection rates](pooled/rates.json) | 529,530,880 device comparisons at whole percentages, including 1,515 downloadable summaries and 8,080 condition rows. See [the interval certificates](pooled/rate-bound.json) for separate limits on the population projection. |

For one device, use the [case reader](../tools/pooled_case.py) to read the requested prefix and rerun both versions, including every action after the first miss. The [commands](../REPRODUCE.md#extract-a-matched-case) compare the two shipped exports against the archive, then use the browser engine to verify all 1,584 member ticks against the CSV files. The case reader checks its own inputs. The registered verification checks the entire study.
