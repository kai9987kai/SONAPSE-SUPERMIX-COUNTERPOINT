# How vulnerable are the comparisons to a different installation?

This post-study analysis uses the sealed V11 and matched follow-up, after seeing the scores. It supplies no policy or training inputs. Report every focal comparison against Guarded and Local in both studies. The two controls, all jobs, the buyer, the public menus, the random draws for choosing plans and the predictor stay fixed.

For each seed, choose one of the four allowed orientations of its own public drawing. In each scenario both buyers must receive the corresponding device responses and deploy the controllers reached on that same orientation. A new physical orientation can change answers, programs and outcomes together on this device. The placement archives preserve all four controller pairs. No change to job weights or removal of devices is allowed.

Ask for the fewest changed installations that would bring the overall mean gain to zero or below. Separately ask for the fewest that would break **any** of the five requirements that are checked per draw in the [stability analysis](pooled-stability-plan.md). Include already failing conditions. Report all component counts, with a missing count when changing even the full set would be insufficient. Keep the crossed confidence interval out of the calculation. As a result, the five-condition radius cannot guarantee that a complete rerun would still pass.

Keep the assignment to each drawing. For each fixed requirement take the worst value possible on a device, compute the drop relative to its installed contribution, then take the largest drops first until the integer inequality fails. This is exact because the objective is additive across devices, all changes cost one and the allowed choices on different devices do not restrict each other. If a single requirement fails, the comparison fails. The minimum over constraints can use a different set of devices for each constraint. This gives an adversarial sensitivity, not a probability or a suggested relabelling of the results.

## Verified counts

[All 64 comparisons](pooled/sensitivity.json) · [Independent check of 512 boundaries](pooled/reorientation.json) · [Viewer](../demo/paired.html)

The entries below are numbers of physical devices, keeping the menus and the job set fixed. The first failure columns consider every requirement except the crossed interval. The separate mean columns ask how many changes would remove **all** of the average advantage over Guarded. The best way to reverse a mean can differ from the best way to fail the consistency check.

| Inspected jobs | Schedule | Replays | First failure / 16,384 | First failure / 65,536 | Requirement on the larger sample | Mean / 16,384 | Mean / 65,536 |
|---|---|---:|---:|---:|---|---:|---:|
| Long | Pulse | 1 | 87 | 293 | Win share | 521 | 1,915 |
| Long | Pulse | 2 | 123 | 376 | Amend family | 1,761 | 7,315 |
| Short | Pulse | 1 | 87 | 293 | Win share | 521 | 1,883 |
| Short | Pulse | 2 | 114 | 243 | Rewrite family | 1,761 | 7,315 |
| Long | Blackout | 1 | 606 | 2,512 | Amend family | 2,692 | 11,024 |
| Long | Blackout | 2 | 248 | 904 | Win share | 1,040 | 4,035 |
| Short | Blackout | 1 | 653 | 2,596 | Rewrite family | 2,715 | 11,107 |
| Short | Blackout | 2 | 248 | 904 | Win share | 1,097 | 4,236 |

On short Pulse jobs at two replays, the most damaging 242 orientation changes still leave a net 1,077 more completed Rewrite pairs across all devices. One more makes that a deficit of 819. A device cannot be moved twice. The buyer and Guarded use the orientation together. All 7,315 winning devices would have to move to erase the mean in this example. On the same workload against Local, the procedure uses the very same set of legal installations.

On the original, uninspected jobs the 16,384-device Standard arm already missed at least one of the five requirements on every row against Guarded. For Pooled in the matched study, three of eight rows already miss. Among the remaining five, two-job Pulse at one replay is particularly sensitive. With 39 targeted changes the Switch family still gains 2,755 pairs. At 40 it loses 280. On Blackout it takes 84 changes at one replay and 140 at two to push the win share below 80% on either length.

## Why five conditions need four types of calculation

* Each family's net count must be at least one. The summed count across the four equal-sized families sets the sign of the mean.
* If `W` devices win and `L` lose, coverage requires `W+L ≥ ceil(n/10)`. The 80% share requires `W−4L ≥ 0` provided coverage holds.
* The lower win bound above one half already follows from these two conditions at either sample size. With `d` changed devices and a fair coin, the chance of at least 80% heads is at most `(243/512)^(d/5)` by applying the exponential moment with base two. Even the smallest `d` allowed by coverage gives a bound below 5%.
* The upper loss bound at most 5% holds through 773 losses for the first sample and 3,184 for the second. The [compact check](../tools/pooled_sensitivity.py) finds those cutoffs by summing exact binomial masses with denominator `20^n`. The [other implementation](../tools/pooled_reorientation.py) uses SciPy's binomial distribution to verify them.

The compact implementation reconstructs the installed orientation with the simulator seed and checks every scoring ID. The second implementation finds a shared orientation by matching the observed programs across both schedules and both budgets, without using the simulator seed to select a branch. It actually changes each selected device in a fresh copy of the installation index. For each finite positive minimum it recomputes the failing sum and the last acceptable sum. Zero means failure at the original configuration, while null in the count file means failure cannot be induced by any such move. The independent file gives a boundary pair only for finite positive minima.
