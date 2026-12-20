# Inspection transfer on the same jobs

This is an extra test, specified after the locked log reported success on the two inspected suites. It does not participate in either [registered decision](../PROTOCOL-v11.md). The planner, all ten deployments, all 16,384 seeds and the underlying 524,288 inspected job pairs stay fixed. There is no refit. Report every setting, including ties and failures. Never use this study to pick the better controller for an individual device.

## What varies

Hold the preceding and terminal jobs constant. Use three alternative banks of 32 checks, with a RESET after each check. Measure exact performance over **all ordered pairs** of settings per job. The first bank uses the original inspection scripts. Its exhaustive recombination exposes the effect of finite pairing in the registered crossing. The other two banks are new, each with these five binary switches.

* Set B first, then A. Draw each bit independently so equal values are possible.
* Read their XOR, arm the edit, and either cancel it or wait one step.
* Try a swap or flip A. Read XOR again, wait one step and try the same edit or the other edit without rearming. That second attempt should do nothing.
* For **Retry**, finish by reading B and A. For **Parity**, observe only the XOR after the second attempt. Finish with a reset in each case.

No new scripts are supplied to any buyer. The changed order, edit retry, equal-value cases and parity observations depart from practice. The two new banks differ only in their final observation. There are 32 different scripts per bank. Every full job still has the original hidden cue, delay and contrasting final action.

## Scoring

For each of the 24 deployed programs and the reference, prove that RESET always leads to the initial state with the correct action. Compare the first error and outputs of the component jobs against the sealed record in [component replay](../tools/sentinel_parts.py). Compare the script outcomes with a second implementation of the domain. For program i that passes K of 32 scripts and passes a given job with the checks removed, exactly K squared of the 1,024 possible replacements also pass. If the job alone fails the number is zero. A common script passes both histories or neither. Do not square K twice.

Integrate those settings out exactly. As in the original comparison, a seed wins if its average number of clean pairs is higher than its comparator. Report all eight long/short by schedule by budget contrasts with Guarded and all eight with Local **per bank**. Use the original consistency criteria as diagnostics. For 20,000 paired bootstrap draws with seed 84126507 resample whole jobs in each family and seeds with replacement. Share the draws across banks. Resampling compressed profiles preserves the exact frequencies. Keep the same family means, coverage and tail bounds. Count a job once for uncertainty. Recombination does not provide millions of additional independent observations.

This is a stress test of the frozen transactions. It cannot replace a replication on fresh devices or the original jobs without inspections. It is separate from the viewer's inspection-frequency controls, which retain each job's own scripts.
