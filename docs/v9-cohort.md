# V9 paired histories

The [generator](../delta/cohort.py) keeps all [26 previous task families](v8-cohort.md) with fresh keys prefixed by `v9/`. Only the familiar and missing-value families appear in development and validation. Four new families carry equal weight in the locked primary score. The [task](v2-task.md) and [complete-history scorer](v3-cases.md) stay unchanged.

Each new history lasts 120–127 ticks. Two members of a pair differ at one event and require identical actions up to the last tick. Each member has **at least twelve armed edits and twelve adjacent spent attempts**, up from ten each in V8. The final question follows 8, 16, 32 or 64 IDLE ticks. The controller receives the events sequentially, with no cue location, paired history or reference answers. A clean pair requires correct actions throughout both histories.

## Four ways to conceal a difference

| Family | Single cue | What must survive |
|---|---|---|
| Curtain | Opposite writes to A | One register remains empty throughout the edit path. Intermediate questions ask for that empty register or parity, so every answer before the late fill is WAIT or UNKNOWN. A late write fills the empty register and a direct query reads the newly written bit. Only the last query reveals the hidden contrast. |
| Hinge | ARM or IDLE when disarmed, or CANCEL or IDLE when armed | Both known bits pass through a long shared edit path. Set B opposite to the resulting A. The cue controls whether the last edit takes effect. A common overwrite of B then leaves the difference only in A. |
| Fuse | Spend a pending edit or rearm it | Halfway through a shared edit path, one member edits before a write to A and the other edits afterward. A shared write to B leaves a difference in A. Later decoy reads and writes follow the unaffected register through the remaining edits. |
| Phantom | Write one bit into A or B | Exactly one register is occupied, in opposite positions. Parity stays unknown despite the edits. A final write to B destroys the only bit in one history and fills the empty slot in the other. The terminal question distinguishes a known answer from UNKNOWN. |

At the Hinge cue, either a flip or a swap changes A because the registers hold opposite bits. In Fuse, if the midpoint operation is a swap, the write to A supplies the complement of the old B. The twin that swapped early keeps this new A. The one that swapped late gets the old B. A flip instead gives opposite values by construction.

## Varying which operations matter

Each group of 32 pairs crosses four delays, four repeating patterns of armed operations and two cancellation settings. The patterns are flips alone, swaps alone, two swaps then two flips, and alternating flips and swaps. The single-operation histories never include the other edit, even as a spent attempt. Half the histories omit cancellation. The rest include a cancelled edit in each full group of four stages, with its position drawn independently. Thus a policy can be tested both where it needs many different operations and where a smaller repertoire suffices. This is increased edit density and breadth of conditions. Some single-operation histories may be easier for a given controller.

An ordinary stage executes ARM, one edit and an immediately repeated spent attempt. One additional event comes before, during or after this sequence. It can be a safe observation, IDLE, a repeated ARM while armed, a spent edit while disarmed or, in Fuse after the cue, a write to the decoy register. A cancellation stage instead executes ARM, CANCEL, a spent attempt, ARM and two attempts. An armed operation may leave the data unchanged, for instance a flip on a missing A.

For `k` stages, the cost is `4k` without cancellations or `4k + 2 floor(k/4)` with cancellations. Use fixed overhead 4 for Curtain and Phantom or 8 for Hinge and Fuse, plus the IDLE delay and the final query. Choose a length uniformly from the shortest admissible length of at least 120 allowing twelve stages through 127. Fill the available space with as many complete stages as possible. Any remaining ticks are read-only context after the first question on empty registers.

For every 64 pairs each delay, pattern and cancellation setting occurs with both direct and parity terminal questions. Presentation order uses the bit parity of the index inside each group of 32 combined with one independent random bit for the group. Curtain, Hinge and Fuse have opposite known final answers. In Phantom the supplied bit is complemented in both members when necessary to balance known LEFT and RIGHT answers. Only the task semantics determine valid words and labels. No controller, learned response or benchmark score enters the generator.

The audit parses the free choices in the first history, reconstructs both members, checks output equality until the last tick, verifies exposure and orientation, rejects duplicate histories and hashes the ordered length-prefixed event bytes. The campaign additionally checks histories against earlier editions and other splits. [Negative-key tests](../tests/test_delta_cohort.py) inspect states independently and compare the fast and direct scorers.

~~~sh
python -B -m unittest discover -s tests -p test_delta_cohort.py -v
~~~
