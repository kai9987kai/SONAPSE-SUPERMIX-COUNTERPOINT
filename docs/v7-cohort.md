# V7 paired histories

The [generator](../prism/cohort.py) keeps the [pending-edit rules](v2-task.md), [four-event scorer](v3-cases.md) and all [18 V6 families](v6-cohort.md). It gives the earlier generator fresh keys prefixed with `v7/`. Development and validation still contain only familiar and missing-value examples. The four new families appear only in the locked split and define the primary test.

Every new pair differs at **one event** in two histories of 120–127 ticks. A shared final question follows 8, 16, 32 or 64 IDLE events. Complete success requires correct actions at every tick in both histories. Each member includes at least **eight armed edits and eight inactive attempts immediately following edits**, up from six each in V6. An armed edit can leave values unchanged, for example when A is empty. The controller sees the events in order. It receives no pairing information, cue locations, labels or reference states.

## What changes

| Family | Single cue | Consequence |
|---|---|---|
| Handoff | ARM or CANCEL while already armed | A flip creates a difference in A. Each subsequent active edit has one distractor write before it and a second, opposite write afterward. Both writes follow the same logical value, changing registers at every swap. A parity read alternates between sampling before and after the second write. |
| Orbit | SWAP or IDLE while armed | SWAP consumes the pending edit. IDLE leaves it for a flip after a parity read. Equal starting values then differ only in A, unequal values only in B. A random sequence of active edits is followed by its exact reverse. Intermediate direct and parity reads check the path even when the final registers are restored. Inactive attempts and intervening events are drawn separately in both halves. |
| Occlusion | Write the same value to A or B | Each member holds exactly one known bit, in opposite registers. Every two stages execute one swap and one flip, in random order. Parity remains unknown in both members while direct reads reveal which register is empty. A shared late write fills the empty register in one member and overwrites the only bit in the other. |
| Residue | ARM or RESET while armed | Short episodes repeatedly reset a pending edit, immediately attempt an inactive edit and then run a fresh guarded operation. After the cue, both registers are rewritten identically. The parity read still agrees. Only the pending flag differs, so the next flip separates the two branches. |

Handoff, Orbit and Residue end in opposite known answers. Occlusion ends in one known answer and one UNKNOWN. The known answer is balanced between LEFT and RIGHT. In every family half of the terminal questions ask for parity. The remaining half ask about the register carrying the difference.

## Sampling and verification

Each block of 32 crosses the four delays with three binary choices. A separate random bit per block combines with the parity of the index within the block to order the twins and balance the first member's answers. Occlusion also balances the known answer by toggling the supplied value in both members when necessary. These rules use only the task semantics. No candidate or score influences generation.

For delay `d` and fixed overhead `f` (9 ticks in Handoff, 10 elsewhere), sample length uniformly from `max(120, f + 48 + d + 1)` through 127. Fill the available space with pairs of six-tick stages. In Residue the same twelve ticks cover one eight-tick stage before the cue and one four-tick stage afterward. Any remaining space becomes read-only context immediately after the initial query.

The audit parses the first history's free choices and reconstructs both admissible histories. It checks metadata, orientation, grammar, answers, edit counts, exact duplicates and the earlier families. It records the SHA-256 digest of length-prefixed event bytes in order. The campaign separately checks intersections with earlier editions and other splits.

The [tests](../tests/test_prism_cohort.py) use only synthetic negative keys. They check the state relationships using the task interpreter, detect corrupted layouts and compare the fast scorer with the original tick-by-tick scorer on correct and defective controllers.

~~~sh
python -B -m unittest discover -s tests -p test_prism_cohort.py -v
~~~
