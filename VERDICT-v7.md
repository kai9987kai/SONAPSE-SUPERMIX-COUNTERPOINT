# V7 · Does Targeted beat Peak with the same predictor?

**Yes on the registered Scan schedule and the fixed-sensor replication, at both one and two replays.** The gain depends on when questions are available. With unrestricted questions Targeted and Peak deployed identical controllers on all three panels. Neither the 80% all-seed wins rule nor the promotion test passed on any panel.

[Explore all seven conditions](demo/prism.html) · [Watch a one-replay win](demo/live.html?archive=handoff-50002-1-win#v7=50002,1,peak,scan) · [Planning and limits](docs/v7-planning.md) · [Reproduce](REPRODUCE.md)

## What changed

When a particular flag reading is scheduled for the second purchase, a greedy first question can duplicate it. Targeted plans four questions, taking into account the answers it might get. For each leading hypothesis at each checkpoint it requires either the same prediction Peak would make or exact recovery of that hypothesis. The condition is enforced during planning using simulated replies. Only the answers actually purchased on a policy's own path reach its predictor. An incorrect answer from outside the initial leading family could invalidate this protection.

Both methods use the unchanged V5 program family, compatibility rule, weights, first maximum and 476-byte prediction format. Peak applies its V6 Gini rule to the same public windows, with the original tie order. Each replay pays for two terminal replies. In Scan the first checkpoint therefore costs 78 labels and the second 80. Mean first-checkpoint input lengths were 271.67 events for Targeted and 272.20 for Peak. Offline search effort differs.

## Held-out results

All 2,048 training seeds faced the same 112,640 previously unused pairs, with 5,120 per family. The four [new families](docs/v7-cohort.md) contain 20,480 primary pairs per seed. Success requires correct actions on every tick of both histories. Each row covers 41,943,040 paired outcomes. The pointwise 95% intervals below resample whole training seeds and paired layouts together. Panels share both. Do not treat individual seed–pair outcomes or panels as independent replications.

| Panel | Replays | Targeted | Peak | Gain in percentage points [95% interval] | Wins / ties / losses |
|---|---:|---:|---:|---:|---:|
| Scan | 1 | 60.33% | 44.02% | +16.31 [14.70, 17.97] | 334 / 1,714 / 0 |
| Scan | 2 | 94.54% | 80.53% | +14.01 [12.55, 15.63] | 287 / 1,761 / 0 |
| Fixture | 1 | 61.60% | 37.67% | +23.93 [22.12, 25.73] | 490 / 1,558 / 0 |
| Fixture | 2 | 94.54% | 70.76% | +23.78 [22.02, 25.54] | 487 / 1,561 / 0 |
| Open | 1 | 52.23% | 44.03% | +8.20 [7.03, 9.42] | 168 / 1,880 / 0 |
| Open | 2 | 95.29% | 83.42% | +11.87 [10.50, 13.38] | 243 / 1,805 / 0 |
| Burst | 1 | 48.52% | 45.44% | +3.08 [2.34, 3.81] | 63 / 1,985 / 0 |
| Burst | 2 | 83.03% | 75.46% | +7.57 [6.44, 8.69] | 155 / 1,893 / 0 |
| Static | 1 | 66.96% | 66.96% | 0 [0, 0] | 0 / 2,048 / 0 |
| Static | 2 | 100% | 100% | 0 [0, 0] | 0 / 2,048 / 0 |
| Shuffled | 1 | 60.07% | 60.07% | 0 [0, 0] | 0 / 2,048 / 0 |
| Shuffled | 2 | 98.05% | 98.05% | 0 [0, 0] | 0 / 2,048 / 0 |
| Cold | 1 | 18.84% | 18.84% | 0 [0, 0] | 0 / 2,048 / 0 |
| Cold | 2 | 68.49% | 68.49% | 0 [0, 0] | 0 / 2,048 / 0 |

The [registered rule](PROTOCOL-v7.md) requires positive gains across all four new families and a positive lower interval bound, at least 205 differing seeds, at least 80% wins among differences and two binomial bounds. Scan and Fixture cleared it twice. The smaller differences in Open at one and Burst at both fell short of 205. The largest win count, 490, fell well below the strict 1,639. No one-replay score reached the required 90% for promotion.

The [binding breakdown](docs/v7/bindings.csv) covers all 24 assignments with 67 to 104 seeds each. Both Scan and Fixture improved on 20 assignments at one replay and 16 at two. The others tied. The [counterfactual solver](docs/v7-planning.md) also holds each menu fixed while considering every binding. It finds no further exact-recovery headroom over Peak on unrestricted menus in this experiment.

## What the other controls show

**Myopic was the strongest validation control on every scheduled panel.** It looks ahead only within a single replay and omits the protection constraint. It beat Targeted by 1.48 points in Scan at one replay (71 losses for Targeted, 58 wins, 1,919 ties) and tied it at two. It tied on Fixture at both. In Open it led by 8.47 points at one and lost by 2.00 at two. In Burst it led by 4.22 and 5.63. Planning for a scheduled second read accounts for much of the improvement. The extra protection can cost average accuracy. These results do not establish that deeper planning beats every simpler policy.

Against Entropy, Scan gained 24.40 and 27.36 points and Fixture gained 28.47 and 46.42. Cold lost 1.31 points to Entropy at one, with a crossed interval of [−3.10, 0.46], and gained 38.01 at two. Claims about other baselines should stay specific to the panel and budget.

## What was protected?

Across 28,672 paired deployments at one and two replays, 2,227 differed from Peak. Each change replaced an incorrect controller with one matching the reference on every reachable history. The other 26,445 were byte-identical. Numbers count panel–seed–budget combinations. In Scan the number of exact controllers rose from 813 to 1,147 at one and from 1,612 to 1,899 at two. Clean-pair accuracy can be higher than exact recovery. For example, several wrong controllers still passed Residue.

There were zero primary pair losses to Peak. All 616 family averages over seven panels, 22 families and four budgets were at least as high as Peak's. At four and eight replays the two policies produced identical tables. This evidence concerns deterministic devices in the leading family. The hand-coded reference remains exact. No general advantage on arbitrary devices, noisy inputs or unrestricted replay follows.

* [Scan seed 50002](demo/live.html?archive=handoff-50002-1-win#v7=50002,1,peak,scan) illustrates duplication. Peak's first question reduced 56 candidates to 33. Its scheduled second question left all 33. Targeted asked about a different command first, leaving 12, then six. Its controller solved all 20,480 new pairs. Peak solved none. [Paid questions](examples/v7/scan-win/questions.csv)
* [Fixture seed 50002](demo/live.html?archive=handoff-50002-2-win#v7=50002,2,peak,fixture), [Open seed 50009](demo/live.html?archive=handoff-50009-2-win#v7=50009,2,peak,open) and [Burst seed 50054](demo/live.html?archive=handoff-50054-1-win#v7=50054,1,peak,burst) show additional differences at the first wrong action.
* [Scan seed 50011](demo/live.html#v7=50011,1,myopic,scan) lost to Myopic. Load the [saved pair](examples/v7/scan-loss/pair.json) in that lab to inspect the failure on tick 28. [Compare the questions](examples/v7/scan-loss/questions.csv)

[All 140 scores and costs](docs/v7/curve.csv) · [112 comparisons](docs/v7/comparisons.csv) · [Every Peak comparison by seed](docs/v7/peak.csv) · [Shortest failure witnesses](docs/v7/witnesses.csv) · [Decisions](runs/v7/decision.json) · [Independent checks](docs/v7-audit.md) · [Receipt](runs/v7/receipt.json)
