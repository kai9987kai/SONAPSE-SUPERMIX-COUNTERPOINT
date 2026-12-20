# How to check the V11 result

[Registration](../configs/freeze-v11.json) · [Study design](../PROTOCOL-v11.md) · [Commands](../REPRODUCE.md) · [Evidence index](v11/release.json)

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
