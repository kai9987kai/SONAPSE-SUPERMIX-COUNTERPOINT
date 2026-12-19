# Finite memory certificate

Each tick consumes a single event byte and emits a single action. There is no
timer, feedback of previous actions or episode identifier. The wire order is
defined in [events.py](../counterpoint/events.py). A valid sequence can start
with any event in the full task. Both slots begin unset. Updates take effect
before the next tick and reads preserve both slots.

| ID | Event | Effect | Output |
|---|---|---|---|
| 0, 1 | SET_A0, SET_A1 | Overwrite A with 0 or 1 | WAIT |
| 2, 3 | SET_B0, SET_B1 | Overwrite B with 0 or 1 | WAIT |
| 4, 5 | DRAFT_A0, DRAFT_A1 | Ignore | WAIT |
| 6, 7 | DRAFT_B0, DRAFT_B1 | Ignore | WAIT |
| 8 | DISTRACTOR | Ignore | WAIT |
| 9, 10 | QUERY_A, QUERY_B | Read the selected slot | Answer |
| 11 | QUERY_XOR | Read the bits' exclusive OR | Answer |
| 12 | RESET | Clear both slots | WAIT |

WAIT is 0. A known 0 emits LEFT (1) and a known 1 emits RIGHT (2).
Any unset operand makes the answer UNKNOWN (3). Invalid event IDs are rejected
without a transition or output. The reference encodes unset, 0 and 1 as
digits 0, 1 and 2. State ID is `3 * digit(A) + digit(B)`, initially 0.
Controller state names may differ while outputs agree.

## Exact bounds

| Scope | Legal traces | Minimum states | Pair witnesses |
|---|---|---:|---:|
| Fork | One A write, zero or more distractors, then one QUERY_A, and all prefixes of these traces | 2 | 1 |
| Single slot | Any word over IDs 0, 1, 4, 5, 8, 9, 12 | 3 | 3 |
| Two slots | Any word over IDs 0 through 12 | 9 | 36 |

Each prefix in [the certificate](../data/witness.json) reaches a different
required memory. For every pair the file supplies a common legal continuation
that elicits different answers. These probes are all one tick long. A
deterministic controller starting the probe in the same state must answer
identically, so every pair needs separate states. The fork has no initial
unknown query and one bit suffices. Allowing an unset A to be queried brings
the single-slot minimum to three states. For both slots, a write to each
known slot reaches any of the nine combinations. Query a differing slot to
tell any two apart.

The upper bounds are executable tables. For the single-slot and full
alphabets, breadth-first reachability removes inaccessible rows. Partition
refinement splits rows by emitted actions and successor blocks until stable.
The fork uses an explicit latch. A separate product traversal checks outputs
for every legal transition from every reachable pair of reference and
candidate states. The fork traversal includes a pre-cue phase and ends at
the query. Initial and post-zero histories can share a latch state because
only the latter allows a query. Cells outside a restricted grammar carry no
guarantee.

For exact feasibility at a state budget k, the incompatible prefixes exclude
every k below the stated minimum. At or above it the supplied table is a
solution. No enumeration of all transition tables or search timeout is
needed. These bounds cover exact deterministic output on the stated
languages. They say nothing about required states at a target empirical
accuracy or on another task.

## Calibration and replay

The three A histories in `calibration` end in the same 16 distractors.
They contain only drafts, an overwrite to 0 followed by a misleading draft,
or an overwrite to 1 followed by a misleading draft. QUERY_A produces
UNKNOWN, LEFT and RIGHT respectively. Any deterministic rule that sees only
the last 17 input tokens including the query must give the same answer
on all three, so it cannot solve the answerable pair. This obstruction
also holds for shorter windows.

Deliberately redirecting state 6 to state 3 loses the distinction between
A=1 and A=0 when B is unset. Breadth-first product search finds the shortest
disagreement on SET_A1 followed by QUERY_A. Both machines first wait and
then the damaged machine emits LEFT where RIGHT is required. The stored
replay rows are `[event, reference_next, reference_output, candidate_next,
candidate_output]`. This is a defect introduced for checking.

From the project root, regenerate and verify with

```text
python -m counterpoint.witness
python -I -S tools/verify_witness.py data/witness.json
python -m unittest discover -s tests -p test_exact.py
```

The independent checker uses only the standard library. It reimplements
the event rules with signed slots, checks prefix reachability and legal
separators, validates the entire legal product and rebuilds the negative
control. Pass `--candidate table.json` to check another full-domain machine.
The JSON shape is an array of rows with 13 `[next_state, action]` cells per
row and initial state 0. A disagreement exits with a shortest replay.
