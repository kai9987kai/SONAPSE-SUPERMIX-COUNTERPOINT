# V11 · When Targeted beats Guarded

**Targeted passed all eight consistency checks against Guarded on the jobs with write inspections.** It also passed all eight against Local. On separate fresh samples of the older jobs, Standard raised average accuracy in every comparison but passed **0/8** against Guarded and **8/8** against Local. **Most seeds tied.** The stricter test and the promotion gate failed. Keep the workload explicit when choosing a buyer.

[Main comparison](demo/sentinel.html) · [Registration](PROTOCOL-v11.md) · [Results by schedule](docs/v11/results.md) · [Evidence checks](docs/v11-audit.md) · [Reproduce](REPRODUCE.md)

## What changed

The buyer now considers which mistakes might matter to the job. For each menu it plans a sequence of **four paid answers** that can branch on previous replies. The plan must preserve every exact Guarded and Local recovery at the first and second replay on a supported drawing. A forecast over 524,288 public rehearsal histories estimates the value of the remaining imperfect programs. An offline linear program aims to improve the weakest family while controlling how often devices lose. Targeted anticipates two early register checks. Standard anticipates none. See [a worked purchase](docs/v11-planning.md) and [the fitted mixtures](configs/sentinel-policy.json).

The public diagram helps choose questions. All buyers use the V5 predictor with the same 840 weighted hypotheses, including 24 initial leaders on the main schedules. The same terminal answers remove inconsistent hypotheses. The first surviving maximum in the same order wins. The diagram never filters that set. A trusted setup costs 72 answers. One replay costs two more, and the second costs another two on the same branch. Each device question uses a fresh physical coordinate. Raw input strings can recur across the trusted and device channels. Every deployed CPT1 controller is 476 bytes. Offline planning work, elapsed time and input ticks may differ.

## Registered experiment

The [frozen study](configs/freeze-v11.json) used **16,384** new seeds from 401001 through 417384 and **1,081,344** unseen pairs in 42 families. That is four times the seeds and about 3.9 times the pairs in V10. It kept the previous 15 schedules, added two, and ran ten buyers at budgets 1, 2, 4 and 8. The pairs comprised 2,162,688 histories with 356,122,516 reference ticks. Success requires every action to match on both histories, including the preceding job when present.

**Long** begins with a separate job, then two write checks and a delayed contrast. **Short** omits the preceding job. The checks exercise committed and cancelled edits, swaps, flips and varied delays. The longest history contains 279 ticks. Each inspected suite uses 262,144 pairs. **Double** and **Single** use the old V10 and V9 tasks, each with 65,536 new pairs across four families. The rest exercise the earlier conditions. The task families were known. The individual cases and installed devices were held out. See [case construction](docs/v11-cohort.md).

A seed wins if its program completes more pairs across the four equally weighted families. For each row the existing gate requires a gain in every family, a positive lower endpoint of a crossed 95% interval, at least 1,639 changed seeds, at least 80% wins on changes, an exact one-sided 95% win lower bound above 50% and an overall loss upper bound of at most 5%. Strict success requires the first two conditions and 13,108 outright wins. The 2,000 paired bootstrap draws resample seeds and complete pairs separately. The intervals below are pointwise. Reused devices, jobs and program IDs make the comparisons dependent.

## With both inspections

All rates are complete-pair accuracy. Gains and intervals are in percentage points. The counts compare Targeted with Guarded. The last column gives the gain over Local on these same jobs. Differences use the unrounded counts.

| Jobs | Schedule | Replays | Targeted | Guarded | Gain | Crossed 95% | Wins / ties / losses | vs Local |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Long | Pulse | 1 | 38.384% | 38.334% | +0.0502 | +0.0462 to +0.0543 | 1,552 / 14,552 / 280 | +0.130 |
| Long | Pulse | 2 | 75.657% | 75.554% | +0.1033 | +0.0975 to +0.1093 | 1,761 / 14,623 / 0 | +12.569 |
| Long | Blackout | 1 | 50.849% | 50.760% | +0.0886 | +0.0834 to +0.0940 | 2,867 / 13,392 / 125 | +0.097 |
| Long | Blackout | 2 | 67.792% | 65.539% | +2.2526 | +2.0212 to +2.4689 | 2,107 / 14,055 / 222 | +12.120 |
| Short | Pulse | 1 | 40.048% | 39.872% | +0.1755 | +0.1619 to +0.1893 | 1,552 / 14,552 / 280 | +0.452 |
| Short | Pulse | 2 | 76.713% | 76.271% | +0.4416 | +0.4202 to +0.4634 | 1,761 / 14,623 / 0 | +11.879 |
| Short | Blackout | 1 | 52.143% | 51.753% | +0.3900 | +0.3744 to +0.4068 | 2,867 / 13,392 / 125 | +0.375 |
| Short | Blackout | 2 | 69.077% | 66.701% | +2.3760 | +2.1473 to +2.5869 | 2,107 / 14,055 / 222 | +11.857 |

* **How often?** Between 10.75% and 18.26% of seeds changed score. Targeted won 84.72% to 100% of those changes. Across all eight checks against Guarded, 10,433 devices tied throughout, 5,837 won at least once and 627 lost at least once. Some won and lost on different checks. No device won all eight. [Overlap counts](docs/v11/overlap.csv)
* **What improved?** All one-replay wins came from two imperfect controllers. Only Blackout at two replays recovered more exact controllers than Guarded, gaining 355 without losing any. Even in that condition 1,752 wins involved two imperfect programs. Pulse at two replays had zero losing seeds, yet Guarded still won individual pairs. At four and eight replays both reached the exact controller on every primary device. [All budgets](docs/v11/curve.csv) · [Paired differences](docs/v11/comparisons.csv)
* **Was it extra input?** Mean input cost relative to Guarded ranged from −0.365 to +0.002 ticks per early deployment. Gains stayed positive on devices with equal input ticks in all eight comparisons. This subset is descriptive. See the [cost and outcome table](docs/v11/comparisons.csv).
* **Did it repeat?** The [secondary plan](docs/v11-diagnostic-plan.md) separated the first 8,192 seeds and half the cases from the remaining seeds and cases. Both halves reproduced 8/8 against each control with inspections and 0/8 against Guarded and 8/8 against Local without them. With 20,000 draws and a Bonferroni adjustment across the eight inspected tests against Guarded, the smallest lower endpoint was +0.0453 points on the full sample and +0.0407 in the weaker half. These are subdivisions of this study. [Replication results](docs/v11/replication.csv)

## Original tasks without inspections

Standard used the same planner with the zero-check forecast. Its average rose in all eight comparisons. Every row missed one of the six requirements against Guarded.

| Jobs | Schedule | Replays | Standard | Guarded | Gain | Crossed 95% | Why it missed |
|---|---|---:|---:|---:|---:|---:|---|
| Double | Pulse | 1 | 40.232% | 39.996% | +0.236 | +0.210 to +0.262 | Switch −0.091 pp |
| Double | Pulse | 2 | 76.855% | 76.820% | +0.035 | +0.028 to +0.042 | 178 changed |
| Double | Blackout | 1 | 52.392% | 52.315% | +0.077 | +0.069 to +0.085 | 762 changed |
| Double | Blackout | 2 | 67.929% | 66.627% | +1.302 | +1.125 to +1.458 | 1,511 changed |
| Single | Pulse | 1 | 47.872% | 47.302% | +0.570 | +0.522 to +0.623 | Hinge −0.480 pp |
| Single | Pulse | 2 | 80.691% | 80.615% | +0.076 | +0.062 to +0.092 | 178 changed |
| Single | Blackout | 1 | 58.563% | 58.371% | +0.192 | +0.174 to +0.210 | 762 changed |
| Single | Blackout | 2 | 72.198% | 71.107% | +1.091 | +0.941 to +1.229 | 1,511 changed |

The problem is especially sharp on **Pulse at two replays**. Given equally likely placements and these public menus, even a buyer told the workload scores in advance could change at most **3.171%** of the population while winning 80% of differences on either original suite. Requiring 10% to change instead caps the win share at **59.514%**. Both calculations even allow repeated questions. [Rational bounds](docs/v11/ceiling.json) · [Independent calculation](docs/v11/frontier.json)

The [joint analysis](docs/v11/joint.json) additionally requires preserving every exact Guarded success and using one tree across budgets and job lengths. Under the same uniform-placement assumption at most six of eight original conditions could jointly meet the necessary population requirements against Guarded. Keeping all eight Local comparisons reduces that upper bound to **five**. These post-study bounds apply in expectation for these menus and scores. They cannot rule out good luck on a fixed sample or different results with other menus, workloads or predictors. [Assumptions and method](docs/v11-planning.md#which-tests-are-compatible)

## Where the advantage disappears

1. **Choice of objective.** Mean beats Targeted in average score in six of the eight inspected comparisons. Its biggest lead was 0.819 points. Mean passed only four against Guarded. Targeted raised the mean in all eight against V10 Balanced and passed six. The consistency objective can trade away some average accuracy. [All comparisons](docs/v11/comparisons.csv)
2. **Wrong forecast.** On the original jobs Targeted passed only two of eight against Guarded. It lost average accuracy in both lengths on Pulse at two replays and Blackout at one. Standard on inspected jobs passed none against Guarded. Removing both checks from otherwise identical long jobs changed Targeted's Pulse two-replay gap from +0.103 to −0.112 points. [Component replay](docs/v11/parts.csv)
3. **Different inspections.** A supplementary [transfer test](docs/v11-transfer-plan.md) held all 524,288 inspected jobs and buyers fixed and tried all 1,024 ordered script combinations per job in each of three banks. Recombining the original checks gave 8/8 against Guarded. Retry gave 0/8 and Parity 1/8. All retained 8/8 against Local. The largest declines against Guarded were 0.663 and 1.470 points. This exploratory test reuses jobs. [Transfer results](docs/v11/transfer.csv)
4. **Other deployments.** Duplex, Rotary and Eclipse also passed all four inspected comparisons against Guarded. Only Rotary and Eclipse passed all four original ones with Standard. A faulty drawing on Stress cost Targeted 3.49 points on long jobs at two replays. On familiar ID cases it trailed Guarded by 2.94 points on Pulse at two. A valid drawing and the intended workload matter. [Family results](docs/v11/family.csv)

**Promotion failed on all schedules.** This is a controlled synthetic result. The answer budget is matched, the computation budget varies, and the new buyer stays opt-in. The older policies, task families and Live defaults remain available. [Decision table](docs/v11/decisions.csv)

## Inspect the evidence

Use the [main comparison](demo/sentinel.html) to switch buyer, workload, schedule and budget. Follow a [Pulse win](demo/live.html?workload=inspected&suite=long&archive=long-win-21-19#v11=401005,1,guarded,pulse) or a [Pulse loss](demo/live.html?workload=inspected&suite=long&archive=long-loss-17-11#v11=401229,1,guarded,pulse). The [26 examples](examples/v11/replays/README.md) include the paid questions, controllers and complete traces. They illustrate mechanisms and were selected by outcome.

The [main run receipt](runs/v11/receipt.json) has SHA-256 `db08aa6abc39417b871155b105386c6470fa5722193d0af1adb2ae0f0d976129`. The [compact evidence guide](READ-EVIDENCE.md) covers count reconstruction. Use the [full audit](docs/v11-audit.md) and [commands](REPRODUCE.md) for independent buyer, input, statistical and native checks.
