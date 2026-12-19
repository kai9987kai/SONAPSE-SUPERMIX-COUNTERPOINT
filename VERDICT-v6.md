# V6 · Does Targeted beat Entropy with the predictor held fixed?

**Yes in both registered calibration conditions, at one and two replays.** Targeted gained 21.51 and 26.47 percentage points with familiar bindings, and 10.66 and 16.89 points after shuffling four commands. Both panels passed the V5 consistency test. Ties were common. Neither passed the historical requirement to win at least 80% of all seeds. The first replay under a cold start remains a limitation.

[Explore the results](demo/horizon.html) · [Compare the 24 assignments](demo/decisions.html) · [Replay a loss](demo/live.html?archive=mirror-40745-1-loss#v6=40745,1,entropy,shuffled) · [Reproduce](REPRODUCE.md)

## What was held fixed?

The learner must discover the effects of device commands from terminal replies. Each replay buys two more answers. All five policies start with the same evidence within a panel and have identical access to the remaining questions. All use the V5 program candidates, weights, compatibility filter, first maximum tie rule and 476-byte controller format. Only question selection changes. Entropy is the V5 greedy weighted Gini rule. The [independent audit](docs/v6-audit.md) verified its choices and reconstructed the saved tables.

With separate setup inputs, the setup command no longer reveals which device button arms an edit. A screen supplies one reading per device command. Calibration retains the familiar command order. Shuffled randomly reassigns ARM, CANCEL, SWAP and IDLE per seed. Cold uses the same assignments with no device readings to start. The two historical panels retain the original V5 setup information. The evaluator changes input column order to score the device in the canonical alphabet. The learner gets no assignment key.

## Complete-pair results

Each seed faces 16,384 primary pairs across [Mirror, Vacancy, Echo and Splice](docs/v6-cohort.md). A pair counts only if every action in both histories is correct. Each row covers 16,777,216 seed–pair outcomes on shared layouts. Gains include ties and use unrounded scores. Intervals resample whole seeds and paired layouts within families together.

| Panel | Replays | Targeted | Entropy | Gain in percentage points [95% interval] | Seed wins / ties / losses |
|---|---:|---:|---:|---:|---:|
| Calibration · 81 initial labels | 1 | 40.08% | 18.56% | +21.51 [19.08, 24.06] | 256 / 753 / 15 |
| Calibration | 2 | 94.34% | 67.87% | +26.47 [23.64, 29.20] | 280 / 743 / 1 |
| Shuffled · 81 | 1 | 58.92% | 48.25% | +10.66 [8.71, 12.61] | 188 / 822 / 14 |
| Shuffled | 2 | 97.76% | 80.86% | +16.89 [14.45, 19.04] | 183 / 840 / 1 |
| Cold · 72 | 1 | 15.91% | 16.74% | −0.84 [−2.30, 0.54] | 145 / 788 / 91 |
| Cold | 2 | 68.97% | 27.25% | +41.72 [38.80, 44.74] | 619 / 405 / 0 |
| Standard · 153 | 1 | 100% | 100% | 0 [0, 0] | 0 / 1,024 / 0 |
| Standard | 2 | 100% | 100% | 0 [0, 0] | 0 / 1,024 / 0 |
| Lean · 99 | 1 | 92.58% | 90.04% | +2.54 [1.66, 3.61] | 26 / 998 / 0 |
| Lean | 2 | 100% | 100% | 0 [0, 0] | 0 / 1,024 / 0 |

The [registered rule](PROTOCOL-v6.md) requires positive gains in each new family and a positive crossed lower bound, at least 103 differing seeds, wins on at least 80% of those differences and two exact binomial bounds. Calibration and Shuffled passed all four focal comparisons. At one replay Targeted won 256 of 271 non-ties in Calibration and 188 of 202 in Shuffled. As fractions of all seeds those counts are only 25% and 18.36%. The separate strict test needs 820 wins per budget. The one-replay promotion requirement, which includes 90% absolute performance and a ten-point gain over the strongest validation competitor, failed in all five panels.

[All seed totals](docs/v6/entropy.csv) · [All 80 comparisons](docs/v6/comparisons.csv) · [Complete curves and costs](docs/v6/curve.csv) · [Machine-readable decisions](runs/v6/decision.json)

## What planning contributed

[Targeted](docs/v6-planning.md) chooses questions that separate the most likely surviving programs now and at the next checkpoint. It simulates which of those programs greedy splitting could identify, uses that information to break ties and considers the cost of predicting the wrong successor state. It receives the same paid information as Entropy. The offline work differs. At one replay in Calibration, Targeted used 291.81 input events on average and Entropy used 291.03.

| Comparison | Calibration 1 | Calibration 2 | Shuffled 1 | Shuffled 2 | Cold 1 | Cold 2 |
|---|---:|---:|---:|---:|---:|---:|
| Targeted | 40.08% | 94.34% | 58.92% | 97.76% | 15.91% | 68.97% |
| Previous · V5 Targeted | 38.87% | 91.80% | 58.90% | 95.90% | 16.74% | 56.74% |
| Peak · greedy split among leaders | 38.50% | 95.02% | 58.52% | 97.66% | 16.65% | 64.46% |
| Random | 7.62% | 10.26% | 24.52% | 28.81% | 6.54% | 8.90% |

Peak captured much of the benefit and slightly exceeded Targeted at two replays in Calibration. The gap of −0.68 points has a crossed 95% interval of [−1.95, 0.50]. The largest advantage of planning over both Previous and Peak appeared at two cold replays. There Targeted gained 12.23 points over Previous and 4.51 over Peak. These diagnostic intervals are pointwise. The evidence supports a gain over full weighted Gini under calibration. It does not establish that deeper planning always wins.

All four directed methods reached 100% on the new families by four replays in every panel. On Standard and Lean, V6 and V5 Targeted had identical family averages in all 144 comparisons across 18 families and four budgets. The new device scenarios show trade-offs. V6 fell below Previous in 24 of 216 individual family averages there. The largest decline was 2.88 points on Transfer at one cold replay. All earlier implementations, controls and dashboards remain available.

## What happens on individual devices?

The [descriptive breakdown](docs/v6/bindings.csv) groups seeds by their four-command assignment. Every permutation occurred, with 31–55 seeds each. At one shuffled replay, Targeted led on 21 assignments, tied on two and lost on one. At two it led on 19 and tied on five. Weighting assignments equally gives gains of 10.59 and 16.77 points. The registered estimate weights seeds equally.

* [Calibration seed 40002](demo/live.html?archive=mirror-40002-1-win#v6=40002,1,entropy,calibration) started with 56 candidates. Targeted probed cancellation and activation and kept eight. Entropy probed the second register and kept twelve. The first controller solved every primary pair. The second solved none. [Paid questions](examples/v6/calibration-win/questions.csv)
* [Shuffled seed 40745](demo/live.html?archive=mirror-40745-1-loss#v6=40745,1,entropy,shuffled) shows why fewer candidates can be misleading. Targeted reduced 500 candidates to 64 but solved just 187 of 16,384 pairs. Entropy kept 84 and solved every pair. [Paid questions](examples/v6/shuffled-loss/questions.csv)
* [Cold seed 40086](demo/live.html?archive=mirror-40086-1-loss#v6=40086,1,entropy,cold) lost all 16,384 primary pairs to Entropy after one replay. At two replays on [Cold seed 40001](demo/live.html?archive=mirror-40001-2-win#v6=40001,2,entropy,cold), the reverse occurred. Even at two cold replays, with zero losing seed totals, there were 20 individual outcomes solved only by Entropy.

### Why a cold start is different

Among the 840 candidates allowed by the initial setup, 24 assignments tie at the highest weight. Holding the menu ordering fixed and averaging over those 24 possible truths gives a different question from measuring clean pairs. The [assignment explorer](demo/decisions.html) simulates all 24 with seed 40001's ordering. Each method identifies four after one replay. Targeted identifies 16 after two and Entropy identifies six. The actual assignment is number 23. Only its answers are recorded observations. The rest are simulated using the predictor.

An [independent enumeration](docs/v6-ceiling.md) explains the first checkpoint. Of 462 eligible questions, 342 have one answer and the other 120 have two answers among the leaders. Two answers can therefore distinguish at most four of the 24 equally weighted assignments. Entropy already reaches this ceiling. Four answers can distinguish at most 16. Entropy reaches six or seven depending on the tie order. Peak reaches 16, as did Targeted on both independently tested orderings. These [identification bounds](docs/v6/ceiling.json) condition on a fixed ordering and uniform hypothetical assignments. The empirical benchmark samples a binding and an ordering per seed and measures finite clean-pair rates.

## Evidence and limits

Local commit `73db5d9` fixed the [scored sources](configs/freeze-v6.json), [configuration](configs/horizon-v6.json) and [development archive](runs/v6-dev/receipt.json). All 1,024 checkpoints preceded [validation selection](runs/v6/selection.json) and the [acquisition record](runs/v6/acquisition.json). The [test archive](runs/v6/locked-audit.json) covers 73,728 fresh pairs, 147,456 histories and 14,237,030 ticks per table. The 14 earlier families are secondary. The [receipt](runs/v6/receipt.json) binds all 102,400 snapshots. They reduce to 24 different tables, each scored once with original seed weights restored for inference. The [shortest disagreements](docs/v6/witnesses.csv) come from an independent equivalence test over every reachable history.

The [ARM64](runs/v6-arm64.json) and [x64](runs/v6-x64.json) C99 builds agreed on all 690,455,328 native ticks per build, including reset boundaries, across both input representations. The x64 build ran under emulation on the same ARM64 machine.

The command vocabulary, probes and task structure are known. All tested permutations remain within the strongest part of the predictor's prior. Performance could change with additional operations, noisy answers or a different prior. This is local evidence on a finite synthetic task. The hand-written reference solves it exactly.

[Reproduction steps](REPRODUCE.md) · [Execution ledger](LEDGER.md) · [Explorer guide](docs/v6-viewer.md)
