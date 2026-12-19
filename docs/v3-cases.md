# V3 paired histories

V3 uses the [pending-edit task](v2-task.md) and its 18-state reference. The controller starts in state zero for every history. It sees only the current event. A pair succeeds on the terminal metric when both final answers are correct. Complete success requires correct actions on **every tick of both histories**.

## Cohorts

The [generator](../frontier/cohort.py) draws fresh contexts for the five v2 families by adding `v3/` to the layout key. Development and validation contain only `id` and `unknown`. The locked cohort also contains `chain`, `interrupt`, `transfer` and the new `cascade` family. The first three shifts retain their own primary comparison. Cascade gives a separate test of longer compositions.

Every cell has equal-sized blocks of 32 pairs. Each pair differs at exactly one input tick and ends with 8, 16, 32 or 64 IDLE events followed by a shared query. The two final answers are opposite known bits, except in `unknown`, where exactly one member requires abstention. The audit checks group order, lengths, composition, read contexts, balance and unique histories. It hashes each length byte followed by that history's event bytes in file order. Comparing cohorts for overlap requires checking the actual histories across splits.

## Cascade

The two histories differ only at tick 2, counting from zero. A pending command must survive two writes and intermediate queries. A controller then encounters five edits. The first, fourth and fifth execute. The second has no pending command because the first consumed it. The third follows explicit cancellation of a pending command.

Let X denote the final edit and Y the other edit. Each is either SWAP or FLIP_A. Each row continues the same history.

| Events | What the controller must remember |
|---|---|
| Unset query, ARM, varied write, context, other write | Preserve the pending flag through writes and reads |
| X, probes, context, Y, probes | Execute X once and leave Y inactive |
| ARM, context, CANCEL, X, probes | Clear a pending command even after intervening reads |
| Context, ARM, Y, probes, ARM, context, X | Apply the two remaining edits in order |
| IDLE delay, final query | Retrieve the carried bit or the parity of both bits |

Each context contains six independently drawn IDLE or query events shared by both twins. Each probe pair reads A then B. The varied write targets A or B. An active swap moves the varied bit, and a flip preserves the contrast between the two histories. The final question asks for its resulting slot or XOR. The four delays, two choices for X, two starting slots and two question types are fully crossed. Answer order is balanced per block.

Cascade has 60 to 116 ticks. Its five edits, three active commands and explicit cancellation distinguish it from the other evaluation families and the short acquisition probes.

## Scoring and verification

The scorer builds a dictionary of distinct four-event blocks in a batch. For each candidate it simulates every block from every possible entry state, packing the four two-bit actions into one byte and keeping the exit state. Histories then follow those exact transitions from state zero. Candidate reads and IDLE events can change state or produce wrong actions. The scorer checks those effects too.

Only the valid two-bit fields of the final block are scored. The final prediction is read from the true last tick. The first nonzero action difference gives the first error, including transient errors before a correct terminal answer. Each case stores two signed bytes per member, the terminal action and the zero-based first error or −1. The scorer accepts histories up to 127 ticks.

Run `python -m unittest discover -s tests -p test_frontier_cohort.py -v` for deterministic synthetic checks. These compare all per-cell totals and per-member records with the v2 tick-by-tick evaluator on reference and arbitrary controllers. They also exercise every history length from 1 to 127, including terminal errors at tick 126.
