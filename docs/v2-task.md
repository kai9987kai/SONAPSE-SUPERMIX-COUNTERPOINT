# Pending edits • task and paired layouts

An instruction can matter even after both visible registers have been queried. Try `ARM, SET_A0, FLIP_A, QUERY_A` and then replace ARM with CANCEL. The correct final answers are RIGHT and LEFT. Immediate questions after the first instruction alone cannot tell the two histories apart. See the [certificate](v2-proof.md).

## Wire contract

The v2 program uses the same row width and action codes as v1. **Select the task explicitly.** Bytes 4–8 have different meanings in the two tasks. The CPT1 header alone does not identify the task. A controller observes one event per tick. It starts in state 0 with A and B unset and the pending flag off. No answer feedback, history length, seed, group ID, split or future tick is observable.

| Byte | Event | Effect |
|---:|---|---|
| 0, 1 | SET_A0, SET_A1 | Set A, preserving B and the flag |
| 2, 3 | SET_B0, SET_B1 | Set B, preserving A and the flag |
| 4, 5 | ARM, CANCEL | Set or clear the flag, preserving both values |
| 6 | SWAP | If armed, exchange A and B, including any unset value. Clear the flag. |
| 7 | FLIP_A | If armed, complement a known A. An unset A stays unset. Clear the flag. |
| 8 | IDLE | Preserve all memory |
| 9, 10, 11 | QUERY_A, QUERY_B, QUERY_XOR | Read one bit or parity, preserving all memory |
| 12 | RESET | Clear both registers and the flag |

Non-queries emit WAIT (0). A query emits LEFT (1) for zero, RIGHT (2) for one and UNKNOWN (3) if any requested bit is missing. Invalid IDs are rejected. The next tick sees the updated state. The reference ID is `9*armed + 3*digit(A) + digit(B)`, with digits 0, 1, 2 for unset, zero, one respectively. Learned row IDs may differ.

## What makes a pair

Each group has two equal-length histories differing at exactly one tick. Their common suffix includes 8, 16, 32 or 64 consecutive IDLE events and the same query. Any deterministic method using only the last eight observations must produce the same final answer twice. Both members need the right action to solve the pair. A group is the resampling unit.

| Cell | Layout |
|---|---|
| id | One guarded edit. The decisive token either sets the flag or changes a bit. Some writes occur while armed. |
| unknown | One guarded edit. An IDLE replaces one write in one history only. Exactly one answer must be UNKNOWN and its twin must return a known bit. |
| chain | Two distinct edits in either order. Reissue a command between them without writing a register. The decisive token can affect either command or an earlier value. |
| interrupt | After a first edit, arm again. Contrast rearming and cancellation around a write, or reset the pending state, check for missing data and write fresh values before the second edit. |
| transfer | Both edits execute. Overwrite B between them, either before or after rearming. One swap moves the decisive bit. The final probe must read the carried value directly or through parity. |

The first two cells are familiar shapes. Only the three remaining cells include **two distinct edits and an intervening ARM, CANCEL or RESET**. A training probe can append `SET_A0, FLIP_A, QUERY_A` after one edit. That creates a second unarmed edit with no intervening command. It cannot instantiate a reserved shape.

Each cell uses complete blocks of 32 layouts crossing four delays, two final operations and four subtypes. Each shifted cell uses both operation orders equally. Answer order is counterbalanced within each block. The unknown cell also balances the known answer between zero and one. Queries are sampled among those that can distinguish the relevant histories. They are not assumed equiprobable. The audit reports their actual counts.

Independent per-layout pseudorandom draws choose writes and read contexts. Each pair gets the same initial missing-value query and three blocks of eight IDLE or query tokens. Both registers are queried after the first of two edits and after any RESET. These checks expose transient mistakes that a terminal score can miss. Lengths range from 38 to 103 ticks. The generator never consults a candidate program.

The [layout audit](../challenge/layouts.py) checks counts, order, lengths, matched suffixes, single-cue differences, opposite or missing labels, disjoint histories within a split, balanced edit orders, and composition structure in the actual input bytes. Each split's digest hashes one length byte followed by every word in file order. This checks identity and is separate from independent correctness of the reference.
