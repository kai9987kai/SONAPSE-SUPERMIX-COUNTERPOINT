# V11 · Checking committed and cancelled writes

The [generator and parser](../sentinel/cohort.py) use the existing pending-edit semantics. Each new pair shares two inspection cycles and then has a single delayed contrasting cue. The final request and the delay are identical on both histories. Every output before the last must be identical under the reference. The contrast must be real. The longer suite also includes an independent predecessor job. A RESET separates each job or check.

## The two inspections

Write complementary values to A and B, observe both, arm the edit, either wait zero to three ticks or cancel with zero or one tick on each side, then attempt a swap or a flip of A. Read both registers and reset. A successful swap and a flip are distinguishable with unequal inputs. Cancelling must preserve both. A five-bit setting chooses the initial value, the first gap, cancellation, the second gap and the operation. When there is no cancellation the gap bits encode a single two-bit duration so all scripts remain distinct. Each possible pair of these 32 settings occurs once per terminal stratum per crossing. The two settings are allowed to coincide. These are public grammar fragments shared across cases. Only full histories and the substantial jobs are required to be new.

## Independent histories

* The long suite uses Dispatch, Interlock, Amend and Unfilled. Draw a fresh predecessor, both checks and then a new delayed job. The predecessor cycles across all four V9 types and 32 strata within each terminal stratum. Its word index is unique within type and block. These histories span 259–279 ticks.
* The short suite uses Ticket, Release, Rewrite and Absent. Draw both checks and the final job, with independent keys. These histories span 138–151 ticks.
* In order, the final tasks are [Curtain, Hinge, Fuse and Phantom](v9-cohort.md). They test value, guard choice, overwrite timing and a missing value. Each stratum combines delay, edit pattern and cancellation. The pair order varies independently in blocks. The measurement requires agreement on both histories through all preceding checks and jobs.

Within each of the eight families, run two complete 32 × 32 × 32 crossings, giving 65,536 pairs. Each terminal stratum gets an independent permutation of the ordered checks, preserving the full factorial counts. Add four new independently keyed blocks of 4,096 pairs per family under the unchanged V10 generator for all 34 older families. This preserves complete predecessor crossings and yields 16,384 pairs in each older family. The total is **1,081,344 pairs**. The original one-job and two-job suites remain separately scored. The other 26 families are diagnostics.

Audit parsed operations, contrasts, order balance, delays, terminal answers, common prefixes and cardinalities. Require disjoint full histories and constituent long jobs across the new splits and against the V2–V10 archives, including V10 component jobs, and the V10/V11 rehearsal words. Paid questions are shorter than these cases. A SHA-256 collision rejects a job. Inputs and cases are archived in shards. In each case file the little-endian unsigned 16-bit records are ordered by controller, pair and member, with terminal answer then zero-based first error. 65535 denotes no mismatch. Historical one-byte archives are unchanged.
