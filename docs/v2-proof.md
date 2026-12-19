# Why the pending edit takes 18 states

**Even the two empty memories must remain distinct.** Compare a fresh controller with one that has seen ARM. Asking for A, B or their XOR returns UNKNOWN in both cases. Now apply SET_A0, SWAP, QUERY_A. The fresh controller ignores the swap and answers LEFT. The armed controller moves the 0 to B and answers UNKNOWN.

An empty memory cannot reveal its flag within two inputs. Queries preserve the flag and report only register values. A write acts identically with either flag. Executing either guarded operation on two empty slots leaves both slots empty. One input must create a difference in the registers before a query can report it, and here a write is needed first.

## Scope of the bound

The result covers deterministic machines with one fixed initial state, one input token and one immediate output per tick. Every finite word over the 13 [task events](v2-task.md) is legal. Time, random state and previous actions are unavailable as side channels. The bound counts distinguishable memories. It does not establish that any particular byte encoding is optimal or bound the score on a restricted test set.

Each register has three possible values. Each of the nine ordered register pairs can be reached by writing just the known slots. An optional ARM creates both flag values for every pair. Across 18 reachable histories, the 153 unordered pairs separate as follows.

| Shortest suffix length | Pairs | A distinguishing observation |
|---:|---:|---|
| 1 | 144 | A or B already differs. Query that register. |
| 2 | 8 | Same slots and different flags. If A is known, FLIP_A then QUERY_A. If only B is known, SWAP then QUERY_A. |
| 3 | 1 | Both slots unknown and different flags. Write A, request SWAP, then QUERY_A. |

A deterministic machine that merges two such histories would have to give identical answers on their common suffix. Thus all 18 states are necessary. A reachable, minimized machine with 18 states matches the task in a breadth-first product traversal, establishing sufficiency. A dense CPT1 program holds 18 × 13 cells of two bytes each plus eight header bytes, totaling 476 bytes.

## Checking the claim

The [producer](../challenge/certificate.py) uses the established graph routines for reachability, refinement and shortest separating paths. The [checker](../tools/verify_v2.py) independently implements the event semantics with the output labels themselves as register values. It verifies each access path, checks every separator on the reference semantics, enumerates all shorter continuations and traverses the product against the supplied machine. It also reconstructs the broken machine by merging the armed empty state into the initial state. The first wrong answer occurs on IDs 4, 0, 6, 9. Its replay stores event, reference next state, expected action, damaged next state and observed action.

From the project root, with the archived campaign available, run the following commands. The first checks the certificate. The second scores a serialized learner against **all** finite words and exits nonzero with a shortest disagreement if it is inexact. Passing the first command alone says nothing about the learned candidate.

~~~sh
python -I -S tools/verify_v2.py runs/v2/certificate.json
python -I -S tools/verify_v2.py runs/v2/certificate.json --candidate runs/v2/113/16/targeted.cpt
python -m unittest discover -s tests -p test_v2_exact.py
~~~

The CPT1 byte layout specifies transitions, not which task the IDs mean. Choose the checker for the intended grammar. A structurally valid v1 table can fail the v2 product. The low-level C interpreter can execute either table because the wire widths and RESET contract are unchanged.
