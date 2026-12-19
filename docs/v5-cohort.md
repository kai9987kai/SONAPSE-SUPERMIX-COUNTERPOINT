# V5 paired histories

The [public generator](../pinpoint/cohort.py) uses the [pending-edit task](v2-task.md) and unchanged [V3 scorer](v3-cases.md). Each split draws fresh examples from the [earlier families](v4-cohort.md) with a `v5/` prefix on the key. Development and validation contain only familiar and missing-value examples. The locked panel adds four new families to the ten earlier ones.

Each new pair has **110–127 events per member**. One input differs and every other event matches, including the last 8, 16, 32 or 64 IDLE events and the terminal question. A controller observes only the event at its current tick. Neither an action nor a label is fed back. Both histories must answer correctly on every tick for complete success.

## New primary families

| Family | Differing event | What the sequence tests |
|---|---|---|
| Braid | SWAP versus FLIP_A | An armed operator acts on two known registers. The results differ only in A for equal operands and only in B for unequal operands. The distractor register is rewritten before each block of four active edits. Every block alternates SWAP and FLIP_A, starting with either. Both orders complement both bits, but the intermediate states differ. Probes after each step expose order mistakes even when the terminal states agree. |
| Burst | A single bit write | Triple attempts repeat the first edit immediately, then try either operator again. Only the first can execute. A six-stage cycle mixes rearming, cancellation and writes to the register that does not carry the contrast. Two direct probes follow each triple. |
| Latch | CANCEL versus IDLE after ARM | Two writes and several reads intervene before the first edit. The two readouts agree until that edit. Its immediate repeat must be inactive. After overwriting B the remaining difference is in A. Later commands span two opposite writes to the same distractor register, interleaved with reads, cancellation or repeated ARM. |
| Partial | One write versus IDLE after RESET | An initial armed flip on an empty A must consume the command, so an adjacent swap cannot move the known B. A reset interrupts a second command. After the cue one history carries a bit while its twin lacks it. A second value is introduced halfway through the subsequent stages. Direct and parity probes test how missing values move through edits. |

Braid, Burst and Latch end with opposite known answers. Partial has one known answer and one UNKNOWN, like the earlier missing-value family. The known value is balanced between LEFT and RIGHT. Half the new terminal questions ask for parity. The rest ask for the slot carrying the contrast.

## Sampling and verification

Each block of 32 pairs crosses four delays and three binary choices controlling layout, operation or cue placement, and terminal query type. A separate block draw reverses the balanced presentation order. Length is sampled uniformly between the feasible lower bound and 127. The lower bound is the larger of 110 and the space required for the minimum number of stages and the chosen delay.

| Family | Prefix | Ticks per stage | Minimum stages |
|---|---:|---:|---:|
| Braid | 11 | 24 | 2 |
| Burst | 6 | 8 | 7 |
| Latch | 14 | 8 | 6 |
| Partial | 15 | 7 | 6 |

After reserving the prefix, delay and terminal query, the generator fits whole stages and fills the remaining ticks with a shared read-only context before the stages. Independent draws select allowed operators, bits, read orders and distractor events. The generator never examines a learned program, model score or mistake.

The audit parses allowed choices from the first history and reconstructs both permitted members. It checks the full event order, cue, reference answers, orientation balance, absence of exact repeats and a minimum of five armed edits, five inactive attempts and five edit attempts directly following another edit per member. These are counts of commands. An armed swap of equal operands or a flip on an empty register can leave the values unchanged. Coverage is reported by length, stage count and operation status. The ordered digest includes the one-byte length before each history. Cross-split history intersections are checked separately by the campaign.

Run `python -m unittest discover -s tests -p test_pinpoint_cohort.py -v` for negative-key fixtures, independent state checks, tampering rejection and agreement with the V2 tick-by-tick evaluator.
