# V10 · Two jobs in one history

Keep all [30 V9 families](v9-cohort.md) with fresh keys. The four V9 contrasts on fresh samples form a required replication. Development and validation retain the two familiar families. The four new locked families each contain two jobs separated by one real RESET. A failure in either job fails the entire pair. The second job is a new contrast. The first job is shared between twins and has its own sequence of armed edits, spent attempts, distractions and terminal query. The reference emits the same action on both histories until their last tick.

| New family | Second job | Contrast |
|---|---|---|
| Parcel | Curtain | Retain a concealed bit until a late fill |
| Switch | Hinge | Decide whether a final edit takes effect |
| Overwrite | Fuse | Preserve the order of a pending edit and a write |
| Blank | Phantom | Distinguish a missing value from a known one |

Each job follows the [V9 grammar](../delta/cohort.py) independently. Each takes 120–127 ticks with at least 12 armed edits and 12 adjacent spent attempts. Each complete history therefore takes 241–255 ticks with at least 24 attempts of each kind. Exact reset handling is necessary in the task. These structured workloads can penalize an imperfect controller twice, although a given assignment can still solve both.

## Crossing the conditions

The [generator](../balance/cohort.py) creates a fresh stream for each job, family and split. Number the pairs in a family from 0. The final job uses index i. Choose the first job from Curtain, Hinge, Fuse, Phantom by floor(i/32) modulo four. Its index is floor(i/128) modulo 32, plus 32 times the sum of floor(i/4096) and twice (i modulo 32). Take its first oriented member. Each block of 4,096 pairs crosses four predecessor families, 32 first-job strata and 32 second-job strata. Repeat the full crossing twice with new histories. The 32 strata combine four delays, four edit patterns and two cancellation settings. Direct and parity questions alternate across the two full crossings on the first job. Only the unchanged grammar and task semantics determine labels.

The audit parses the first job to reconstruct the possible oriented member, parses both final jobs, checks the reset boundary, terminal contrast and orientation, and rejects reuse of an entire history or component job. Twins share their first job by construction. Check prior splits, previous campaigns and the public rehearsal bank for exact word overlap. Hash all full histories in order with a one-byte length prefix. The 16,384 unlabelled rehearsal pairs use shorter edit programs with a leading reset, no two-job crossing, and independent randomness. Their distribution is intentionally related to the known task.

## Error records

Each controller has one four-byte record per pair, two bytes per member in order. The first byte holds the final answer and the second holds the zero-based first error. Offsets 0–254 are valid. Byte 255 denotes a clean history. The old clean sentinel has the same wire representation. Decode the offset as unsigned before mapping 255 to −1 in a display. The [scorer](../balance/batch.py) uses four-tick blocks, masks padding, counts every disagreement and separately checks both terminal answers. Existing V1–V9 files continue to use their original readers.
