# V4 paired histories

The [generator](../focus/cohort.py) reuses the [pending-edit task](v2-task.md) and [V3 scorer](v3-cases.md). It draws fresh histories for the six V3 families by adding `v4/` to the key. Development and validation retain only `id` and `unknown`. The locked split includes the six earlier families and four new primary families.

Each new pair differs at exactly one event. The histories end with the same 8, 16, 32 or 64 IDLE events and the same question. Correct terminal actions are always opposite known bits. Controllers see only the current input event, with no answer feedback or case identifiers.

## Four new families

| Family | History length | What must survive |
|---|---:|---|
| Relay | 66–122 | The initial write differs. At each of six stages a distractor write targets the other slot, following the carried bit across swaps. Every later distractor write complements its previous value. Writes alternate between before and after ARM. |
| Rearm | 68–124 | ARM versus CANCEL changes the pending flag. Reads of both registers agree until the next edit. That edit executes in one twin. Overwrite B, then execute six more edits with repeated commands, cancellations and rearming. |
| Recovery | 70–126 | Apply two edits to one occupied slot. RESET interrupts an armed command. Probe both empty slots and parity, write the differing bit, attempt an unarmed swap, restore the second bit and execute four more edits. The first two edits test the full trace even though RESET erases their terminal effect. |
| Masked | 69–125 | Only one register is ever occupied. Move the known bit through six edits while parity stays unknown. Two extra swaps must stay inactive, one following a spent command and one after cancellation. Every active flip acts on a known A. The last question asks for the occupied slot. |

The six shared active edits contain two to four swaps and at least two flips. Each block of 32 pairs crosses four delays, two initial edits, two final edits and two family-specific variants. The remaining order is sampled from the admissible sequences. Each edit has a shared context of three or four randomly sampled reads or IDLE events before execution. The first five are followed immediately by questions about both slots. A delayed question checks the sixth. Its choice depends on the operation and the carried bit. A terminal swap requires a direct slot read because parity is swap-invariant. Answer orientation is balanced within each block.

## What the audit establishes

The audit finds armed edits from the actual state before each event. For each shared edit, it checks that consuming the flag without changing either register would change an observed answer in at least one member before the next write or command. The extra activated edit in Rearm must also be observable. Some swaps have equal operands in one twin, which is why this check is paired. A failure in the middle can disappear by the last tick. Only the complete-history metric detects every such failure.

For each new family the audit records counts of activated and individually visible edits across the two members of a pair. It also checks the permitted event order, the single cue, all probes, delay, labels and unique histories. A SHA-256 digest covers each history in order, prefixed by its one-byte length. Cross-split overlap requires comparing the history sets separately.

Run `python -m unittest discover -s tests -p test_focus_cohort.py -v` to check synthetic negative-key fixtures. The tests replace each activated edit with CANCEL in turn and replay the complete histories independently. They also compare the unchanged fast scorer against the V2 tick-by-tick implementation and test for tampering.
