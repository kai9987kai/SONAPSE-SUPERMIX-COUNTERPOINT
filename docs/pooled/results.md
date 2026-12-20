# Matched jobs on 65,536 fresh devices

**Targeted passed all eight inspected comparisons against Guarded again.** It passed eight against Local as well. With no inspections, Pooled improved all eight averages over Guarded and passed **five of eight** consistency tests. The previous Standard buyer passed zero on those same devices and jobs. Both passed all eight against Local. The two original Pulse tests at two replays remain out of reach under the uniform placement model.

[Match a device](../../demo/paired.html) · [Protocol](../../PROTOCOL-pooled.md) · [Main verdict](../../VERDICT-v11.md) · [All comparisons](comparisons.csv) · [Scores](accuracy.csv) · [Reproduce](../../REPRODUCE.md)

## What changed since V11?

The first study showed a sharp split between inspected and original workloads. The follow-up tests that distinction on the **same underlying jobs**. The additional [Pooled planner](../../pooled/design.py) can accept an expected loss on one public drawing if it offsets that loss on others. It keeps every exact Guarded and Local recovery on the supported drawings at both budgets. Its public forecast had to match or beat Standard on average at both lengths and budgets. It learned from 524,288 unlabelled practice histories and 16,384 public rehearsal menus. The fit predicted five feasible conditions against Guarded. The registered requirement remained eight.

V11 was already known when this follow-up was designed. The [second freeze](../../configs/freeze-pooled.json) covered 124 files and the pilot receipt. The study used seeds 801001 through 866536, Pulse and Blackout, and seven buyers. It [bound the purchases](../../runs/pooled/acquisition.json) before generating the new jobs. Each buyer used the same V5 predictor with 840 weighted hypotheses, 24 initial leaders and the first surviving maximum. Only paid answers can eliminate hypotheses. Every arm has the same 72 setup answers and two new terminal answers per replay. Replay two continues the first branch. All deployed CPT1s use 476 bytes. Computation and input ticks vary.

The [case ledger](../../runs/pooled/jobs.json) records 262,144 fresh job pairs, 32,768 in each of eight families. Each was scored **twice**, with two mandatory write inspections and with both removed. The buyer, job content, orientation, program and final query stay fixed. The two versions of each job are dependent. The 524,288 scored variants contain 1,048,576 histories and 206,579,888 input ticks. Compare buyers on all 131,072 pairs of a given length and version. A pair counts only if every action in both histories matches.

## What passed?

A win means more complete pairs on one device. An average gain alone cannot pass. All four family gains must be positive, as must the lower end of the crossed 95% interval. At least 6,554 devices must change. At least 80% of changes must be wins. The one-sided 95% win lower bound must exceed 50% and the loss upper bound over all devices must be at most 5%. The strict test requires at least 52,429 outright wins plus the family and interval conditions. **None of the 256 comparisons passed strict.** This study has no promotion decision.

Tables give complete-pair accuracy and the advantage in percentage points over the unrounded Guarded score. The last column compares the same buyer with Local. Intervals are pointwise over 20,000 common draws of device profiles and paired jobs. See the [independent reconstruction](intervals.json) and [all 256 contrasts](comparisons.csv).

### Two inspections · Targeted

Long includes a preceding job, Short omits it. **All eight passed against each control.**

| Jobs | Schedule | Replays | Targeted | Guarded | Gain | Crossed 95% | Wins / ties / losses | vs Local |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Long | Pulse | 1 | 38.347% | 38.299% | +0.0476 | +0.0452 to +0.0500 | 5,924 / 58,496 / 1,116 | +0.125 |
| Long | Pulse | 2 | 75.586% | 75.481% | +0.1048 | +0.0985 to +0.1113 | 7,315 / 58,221 / 0 | +12.327 |
| Long | Blackout | 1 | 50.802% | 50.713% | +0.0896 | +0.0833 to +0.0960 | 11,776 / 53,262 / 498 | +0.096 |
| Long | Blackout | 2 | 68.231% | 66.005% | +2.2258 | +2.1167 to +2.3385 | 8,112 / 56,525 / 899 | +12.674 |
| Short | Pulse | 1 | 40.021% | 39.859% | +0.1614 | +0.1545 to +0.1685 | 5,924 / 58,496 / 1,116 | +0.440 |
| Short | Pulse | 2 | 76.622% | 76.159% | +0.4633 | +0.4476 to +0.4792 | 7,315 / 58,221 / 0 | +11.635 |
| Short | Blackout | 1 | 52.122% | 51.712% | +0.4096 | +0.3953 to +0.4238 | 11,776 / 53,262 / 498 | +0.383 |
| Short | Blackout | 2 | 69.491% | 67.154% | +2.3372 | +2.2286 to +2.4487 | 8,112 / 56,525 / 899 | +12.403 |

* **Ties dominate.** Scores changed on 10.74% to 18.73% of devices per comparison. Targeted won 84.15% to 100% of changes. Across the eight comparisons together, 41,822 devices always tied, 21,201 won and never lost, 510 lost and never won, and 2,003 did both. No single device beat Guarded in all eight. Pulse had 570 wins across both budgets and lengths on the same device, Blackout had 3,348. See the [device profile](../../demo/paired.html?buyer=targeted&peer=guarded&panel=pulse&length=single&budget=2&seed=801013&profile=1#profiles) or use [the compact reader](../../READ-EVIDENCE.md).
* **Which programs improved?** At two replays Pulse had 7,315 winning devices and no losing devices. Individual pairs could still be lost. Only Blackout at two replays added exact recoveries, gaining 1,404 and losing none to Guarded. All one-replay wins were between imperfect controllers. Targeted used 0.001 to 0.345 fewer input ticks on average than Guarded across the four deployments.
* **Mean accuracy can pull in another direction.** The Mean buyer averaged higher than Targeted on six of eight conditions, by as much as 0.829 points. It passed four against Guarded. Targeted had higher means on all eight against Balanced and passed six.

### Original jobs · Pooled

Double includes a prior job, Single omits it. **Five passed against Guarded and eight against Local.**

| Jobs | Schedule | Replays | Pooled | Guarded | Gain | Crossed 95% | Wins / ties / losses | vs Local |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Double | Pulse | 1 | 40.278% | 39.955% | +0.3231 | +0.3056 to +0.3406 | 12,101 / 50,800 / 2,635 | +0.493 |
| Double | Pulse | 2 | 76.770% | 76.742% | +0.0278 | +0.0241 to +0.0318 | 714 / 64,619 / 203 | +12.640 |
| Double | Blackout | 1 | 52.376% | 52.286% | +0.0899 | +0.0835 to +0.0964 | 5,552 / 58,700 / 1,284 | +0.405 |
| Double | Blackout | 2 | 69.195% | 67.090% | +2.1049 | +1.9969 to +2.2161 | 5,603 / 58,707 / 1,226 | +12.446 |
| Single | Pulse | 1 | 47.977% | 47.277% | +0.7000 | +0.6680 to +0.7325 | 12,101 / 50,800 / 2,635 | +1.175 |
| Single | Pulse | 2 | 80.574% | 80.515% | +0.0588 | +0.0512 to +0.0666 | 714 / 64,619 / 203 | +11.849 |
| Single | Blackout | 1 | 58.605% | 58.361% | +0.2431 | +0.2281 to +0.2582 | 5,552 / 58,700 / 1,284 | +1.037 |
| Single | Blackout | 2 | 73.233% | 71.504% | +1.7294 | +1.6371 to +1.8241 | 5,603 / 58,707 / 1,226 | +11.009 |

* **Pulse 1** missed on Single. The Hinge family lost 0.3533 points even as the four-family average rose by 0.7000 points. Pulse 1 passed on Double.
* **Pulse 2** missed at both lengths. Only 917 devices changed and 714 won. The resulting 77.86% win share also misses 80%. Both intervals exclude zero.
* **Blackout** passed all four. At two replays Pooled gained 1,508 exact recoveries over Guarded and lost none. Its mean input cost relative to Guarded ranges from −0.043 to +0.273 ticks across the four deployments.
* **Compared directly with Standard**, Pooled gained on six of eight means. It lost 0.0022 and 0.0041 points on the two Pulse 2 means despite the practice floor. It gained 945 and lost 343 exact recoveries on Blackout 2 relative to Standard. No direct Pooled versus Standard comparison passed consistency. The protected controls are Guarded and Local.

## What do the inspections explain?

Keep Targeted and Guarded fixed in both columns. Adding checks can only take away complete pairs. The relative effect equals the penalty paid by Guarded minus the penalty paid by Targeted. Gains, changes and intervals are in percentage points. Wording such as “loss to win” refers to a device's aggregate relative result. [Paired analysis plan](../pooled-diagnostics.md) · [All 80 effects](effects.csv)

| Jobs | Schedule | Replays | No checks | Two checks | Change | Crossed 95% on change | Loss to win | Win to loss |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2 | Pulse | 1 | +0.1048 | +0.0476 | -0.0572 | -0.0631 to -0.0512 | 901 | 0 |
| 2 | Pulse | 2 | -0.1350 | +0.1048 | +0.2399 | +0.2242 to +0.2558 | 6,194 | 0 |
| 2 | Blackout | 1 | -0.1300 | +0.0896 | +0.2195 | +0.2041 to +0.2352 | 5,730 | 0 |
| 2 | Blackout | 2 | +2.3535 | +2.2258 | -0.1277 | -0.1425 to -0.1127 | 0 | 0 |
| 1 | Pulse | 1 | +0.2290 | +0.1614 | -0.0676 | -0.0809 to -0.0543 | 901 | 0 |
| 1 | Pulse | 2 | -0.3262 | +0.4633 | +0.7895 | +0.7559 to +0.8235 | 6,194 | 0 |
| 1 | Blackout | 1 | -0.2553 | +0.4096 | +0.6648 | +0.6332 to +0.6966 | 5,730 | 0 |
| 1 | Blackout | 2 | +2.4271 | +2.3372 | -0.0899 | -0.1239 to -0.0551 | 0 | 0 |

On short Pulse at two replays the checks cost Targeted 3.5668 points and Guarded 4.3563. The **0.7895-point difference** turns a loss into a win. The checks actually reduce Targeted's lead at Pulse 1 and Blackout 2. The associated counts below illustrate why the forecast matters.

* [Pulse 2, device 801005](../../demo/paired.html?buyer=targeted&peer=guarded&panel=pulse&length=double&budget=2&seed=801005&pin=1&inspect=parcel&pattern=7#pairedLab) goes from 3,278 fewer complete pairs to 1,190 more. On Parcel / Dispatch pair 129 both pass the original job. Guarded first misses at [tick 130 in Live](../../demo/live.html?study=paired&buyer=targeted&length=double&archive=paired&inspect=parcel&pattern=7&checks=2&tick=130#v11=801005,2,guarded,pulse) with the checks.
* [Blackout 2, device 801052](../../demo/paired.html?buyer=targeted&peer=guarded&panel=blackout&length=double&budget=2&seed=801052&inspect=parcel&pattern=2#pairedLab) loses both times. Guarded leads by 7,920 and 1,938. On pair 11 Targeted fails at tick 151 without checks and 134 with them.
* [Pulse 1, device 801014](../../demo/paired.html?buyer=pooled&peer=guarded&panel=pulse&length=single&budget=1&seed=801014&inspect=hinge&pattern=5#pairedLab) shows the opposite reversal with Pooled, from 5,288 more to 3,857 fewer. On Hinge / Release pair 99 only Pooled misses the second inspection.

These examples were selected to illustrate outcomes. Use the [paired viewer](../../demo/paired.html) to cycle through any populated group and download the counts or traces.

## Keep the comparator and forecast visible

Each cell below gives **higher means / consistency passes**, each out of eight. The same assignments and jobs appear repeatedly.

| Buyer | Two checks vs Guarded | Two checks vs Local | No checks vs Guarded | No checks vs Local |
|---|---:|---:|---:|---:|
| Targeted | 8 / 8 | 8 / 8 | 4 / 2 | 8 / 4 |
| Pooled | 5 / 2 | 7 / 0 | 8 / 5 | 8 / 8 |
| Standard | 5 / 0 | 7 / 0 | 8 / 0 | 8 / 8 |
| Mean | 8 / 4 | 8 / 4 | 4 / 2 | 8 / 4 |
| Balanced | 2 / 0 | 5 / 2 | 4 / 0 | 8 / 8 |

## How stable is the result?

**Resample jobs and devices together.** The [sensitivity plan](../pooled-stability-plan.md) recomputes the other five requirements inside each of the same 20,000 draws, keeping the interval calculation outside. All 64 pointwise intervals matched. Targeted satisfied all five requirements on every inspected condition against Guarded in **19,978 draws** and against Local in **20,000**. The 22 misses were 12 on the Pulse 1 long win share and 3 long and 7 short Pulse 2 family gains. The fifth percentile of the smallest family gain across all eight against Guarded was +0.00568 points.

Pooled cleared these five requirements on five original comparisons against Guarded in 10,298 draws, four in 8,182 and fewer in 1,520. It never cleared more than five. The Double Pulse 1 family requirement failed in 7,132 draws. All eight original comparisons against Local cleared them in 19,668. These are [descriptive frequencies](stability.json) on the measured distribution. They do not give the chance of a pass on future tasks.

**Vary the share of jobs with both checks.** Keep the buyer fixed and give both versions of every job weights `q` and `1−q`, with the same `q` for every family and device. Targeted met the five family and device conditions across all eight comparisons against Guarded only **above 97.6147%** inspected jobs. Against Local the threshold was **above 77.0420%**. Requiring a positive lower edge of a common band for mean gains yielded the same boundaries. At 85%, Targeted met both requirements in three of eight against Guarded and eight of eight against Local. Both Blackout comparisons at two replays met them at every rate against Guarded. No other fixed buyer tested met them on all eight against Guarded at any rate.

[Move the slider from 97% to 98%](../../demo/paired.html?buyer=targeted&peer=guarded&panel=pulse&length=single&budget=2&seed=801013&rate=97#mixture). In single-job Pulse at two replays, 7,315 devices win and none lose on either side. The limiting family, Fuse / Rewrite, moves from −0.00552 points to +0.00346. The exact crossing is `18,820,903 / 19,280,812`. A zero family gain fails. The [common band](mixtures.json) encloses 19,000 of the 20,000 recorded joint draws across all 160 endpoint gains and their interpolations. This [post-study calculation](../pooled-mixture-plan.md) describes the recorded sample. It gives no population guarantee or new registered pass.

**Change the physical installations.** Holding all menus and cases fixed, the fewest deliberately chosen orientation changes needed to break one of the five conditions against Guarded was 243 on inspected Short Pulse 2, or 0.37% of the devices. On original Double Pulse 1 it was 40, or 0.06%. [Method and verified boundaries](../pooled-sensitivity.md)

**Give a hypothetical planner the job scores.** Under uniform placements, even without the exact protections, Pulse 2 on either original length permits at most 3.024% expected changes at 80% wins, or 59.073% wins at 10% changes. Under the joint protocol and keeping every Local comparison, at most five original Guarded comparisons can satisfy the necessary population conditions. When expanded over all four placements on each menu, Pooled meets those conditions on five and Targeted meets them on all eight inspected comparisons. These statements apply to the fixed public menus and job scores. The [independent verifier](certificates.json) checks the [integer bounds](../v11-planning.md#checking-the-bounds-from-controller-bytes).

**Try a single plan before finding out whether inspections apply.** On Pulse, meeting the inspected population requirements against both controls implies losing at least 0.236 points in the worst original mean against Guarded. Even requiring the inspected comparisons against Guarded alone forces a loss of at least 0.1747 points on one original comparison. Requiring all original Local comparisons too is already incompatible on Pulse. On Blackout with those additional Local requirements, the worst original loss must be at least 0.0204 points. These are [conditional bounds](bounds.json) on a shared plan, calculated after the study.

## Could another buyer need fewer inspections?

The measured Targeted threshold is 97.6147% against Guarded on the actual devices. The following [separate calculation](../pooled-rate-bound-plan.md) weights all four possible installations on every drawing equally. Under that assumption, **no protected Pulse buyer can satisfy the necessary conditions against both controls at any rate up through 94.4%**. Targeted meets the population conditions above 97.4842%. The gap is unresolved. A single observed collection of devices can differ from these averages.

Each row requires both job lengths and both budgets. The first exclusion lets the hypothetical buyer know the inspection rate. The second also requires that same plan to meet the conditions at 100% inspection. “None” means the calculation excluded no initial interval, leaving feasibility open.

| Schedule | Required controls | Excluded if rate known | Excluded if 100% also required | Targeted on equal placements, positive family gains |
|---|---|---:|---:|---:|
| Pulse | Guarded | 0–92.6% | 0–92.6% | Above 97.4842% |
| Pulse | Guarded and Local | 0–94.4% | 0–94.4% | Above 97.4842% |
| Blackout | Guarded | None | None | At least 90.5048% |
| Blackout | Guarded and Local | None | 0–86.7% | At least 90.5048% |

**Why the limit holds.** Give the planner the job scores and permit any mixture of legal four-answer trees for each menu. The hidden installation is learned only through paid answers. Both checkpoints must preserve every exact Guarded and Local recovery. A device's gain varies linearly with the inspection rate. On any closed range, a win or change requires a win or change at an endpoint. Losing at both ends forces a loss throughout. A family gain cannot exceed the larger of its two endpoint gains.

For a possible plan, subtract the required value from each of those optimistic bounds. If all conditions were satisfied, every nonnegative weighted sum of the resulting differences would be at least zero. The [search](../../tools/pooled_rate_search.py) supplies weights for which even choosing the best tree on each menu gives a negative total. The [standard-library verifier](../../tools/pooled_rate_bound.py) reconstructs the choices and checks all 43 [intervals](rate-bound.json) with integers, including both ends and the absence of gaps. For instance, from 0% through 50% on Pulse, change rate on the shorter jobs and win share on the longer jobs already conflict at two replays against Guarded.

The exclusions even allow zero family gain and omit confidence bounds. The Targeted column uses strictly positive family gains and the same change, share and loss thresholds. It omits interval requirements too. No new plan or comparison verdict was selected. All rates are conditional on these menus, paired jobs, exact protections and deployment rule.

The [sealed follow-up receipt](../../runs/pooled/receipt.json) has SHA-256 `b8a6ed2c530a1ba4fe838e5c1cb5338745a93ab3cdefd0958fb312102b3137b7`. The [audit guide](../v11-audit.md) connects the checks to the raw files. These are finite simulated workloads. The [other inspection banks](../../VERDICT-v11.md#where-the-advantage-disappears) illustrate the risk of extending the result to different jobs.
