# V8 paired histories

The [generator](../apex/cohort.py) keeps all [22 earlier families](v7-cohort.md), the [task rules](v2-task.md) and the [complete-history scorer](v3-cases.md). It passes fresh keys prefixed with `v8/` to the previous generator. Development and validation contain only familiar and missing-value examples. The four new families appear only in the locked split and carry equal weight in the primary score.

The two histories in each new pair differ at **one event**. From that cue onward their reference states remain distinct, yet **every correct action agrees until the very last tick**. Even the intermediate questions conceal the difference. The controller receives one event per tick. It never sees answers, reference states, future inputs, pair membership or cue location. Success requires all correct actions in both histories.

Each history lasts 120–127 ticks and includes at least **ten armed edits and ten inactive attempts immediately following edits**, up from eight each in V7. Each includes at least four active swaps and four active flips. These counts describe demands on the guard logic. A swap can exchange equal values and a flip of an empty A can leave the register empty. The construction increases edit density and delays the first distinguishing output. How difficult it is for a particular controller remains an empirical question.

## Four ways to conceal a difference

| Family | Cue | What survives |
|---|---|---|
| Crossing | SWAP or IDLE while armed | Swapping opposite bits makes the registers complementary across the two histories. CANCEL clears any pending edit. Pairs of guarded swaps and flips, with interruptions and rearming, preserve that relation. Parity always agrees. A late overwrite removes one difference and a direct read checks the overwritten register. |
| Veto | CANCEL or IDLE while armed | Each earlier block contains two active edits and three inactive attempts, including one explicit cancellation. After the late cue both registers are rewritten identically. Two questions still agree. Only the pending flag distinguishes the histories until a shared flip changes A in one member. |
| Shadow | IDLE or RESET while armed | One history retains the first bit. RESET removes it in the other. A flip, an inactive attempt and a write to the other slot establish a shared value. All subsequent writes and direct reads follow that value across swaps while the other bit remains present in only one history. |
| Detour | ARM or IDLE after CANCEL, or CANCEL or IDLE after repeated ARM | A sequence of edits leads to a turning point. The cue allows only one member to flip A. The return trip retraces the active operations in reverse order and reads only the unaffected bit. One member recovers the original two registers and the other returns with one bit inverted. |

The final query follows 8, 16, 32 or 64 IDLE ticks. Half the queries ask for parity, half for the register carrying the difference. Crossing, Veto and Detour end in opposite known answers. Shadow ends in one known answer and one UNKNOWN, with LEFT and RIGHT equally frequent among known answers.

## Sampling and checks

For delay `d` and fixed overhead `f` (11 in Veto, 8 elsewhere), sample length uniformly from `max(120, f + 50 + d + 1)` through 127. Fill the available space with ten-tick blocks. Each accounts for two active edits. In Detour these occupy five ticks on the way out and five ticks on return. Use any remaining ticks as read-only context immediately after an initial query on empty registers.

Every block of 32 pairs crosses delay with three binary choices governing the script and terminal question. An independent bit per block combines with the parity of the within-block index to order each pair. Shadow balances known answers by adjusting the first write in both members. These choices depend only on the generator and task semantics. No learned controller or candidate score informs the generator.

The audit reconstructs the script from the free choices in the first history. It checks both histories, metadata, input grammar, action equality up to the final tick, distinct terminal answers, orientation, edit counts and duplicate histories. The digest covers the ordered length-prefixed event bytes. The campaign checks intersections with other splits, training and earlier editions.

The [tests](../tests/test_apex_cohort.py) use synthetic negative keys, inspect state relationships through the original interpreter, reject tampering and compare the fast scorer with direct tick-by-tick scoring on both correct and defective controllers.

~~~sh
python -B -m unittest discover -s tests -p test_apex_cohort.py -v
~~~
