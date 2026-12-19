# V7 · Can forward planning safely improve on Peak?

[Peak reaches the Cold identification ceiling](docs/v6-ceiling.md). Keep the V5 predictor and V6 Peak including its tie order. Freeze this protocol, the [configuration](configs/prism-v7.json), prior receipts and scored source after development and before validation or test acquisition. Use all 2,048 seeds 50001 through 52048. No optional stopping or retuning. Local CPU with four training workers and three scoring threads. Checkpoint each seed. If training exceeds 900 seconds, resume the same run after checking progress.

## Common experiment

Use V6 shuffled four-command bindings in every panel via Random(seed + 12449). The harness alone knows the key. Reindex device columns to canonical order for scoring. All arms start from 72 trusted anchor answers, the same 840 V5 programs compatible with the stable tree and probe composition, and the same panel screen. Filter by each buyer's own terminal answers. Preserve masses, enumeration, first maximum and 476-byte CPT1 compilation. Each replay buys two answers. Follow one path through 1, 2, 4, 8 replays. Label counts and offered menus match. Offline CPU, input ticks and unique displayed strings may differ.

Schedule a flag sensor on two different ports at the ends of the first two units. Use the first two entries of Random(seed + 9183).sample((4,5,6,8),4). In Scan the first slot allows all register reads, all disarmed flag reads and armed flag reads for the scheduled port. The second slot allows only armed flag reads for that port, with a choice of setup. Use V6's single device token and trusted setup and suffix. Windows are public, preannounced and independent of answers. Exclude a buyer's own earlier purchases. Shuffle all non-tree, non-screen coordinates via Random(seed XOR 0x51A7) as in V6 before filtering. Later units are unrestricted.

| Panel | Start | Initial device screen | First two units |
|---|---:|---|---|
| Scan, primary | 76 | One register per port in order 4,5,6,8, drawing state from [15,16] then register from [0,1] with Random(seed) | Scan |
| Fixture, required replication | 76 | Same ports, fixed state 15 and register 0 | Scan |
| Open, transfer | 76 | Scan | Any first slot, scheduled second slot |
| Burst, transfer | 81 | V6 Shuffled | Scan |
| Static, unrestricted control | 76 | Scan | Any |
| Shuffled, historical | 81 | V6 Shuffled | Any |
| Cold, historical | 72 | None | Any |

Restricted slots can make different questions redundant among the leading programs. That is the intervention. Evaluate unrestricted replay separately.

## Policies

* Peak, the fixed comparator, maximizes Gini among current most probable programs, then full weighted Gini, then seeded order. Entropy uses full weighted Gini. Random uses the first available coordinate.
* Targeted simulates Peak's deterministic branches on hypothetical program votes only. For each initial leader and each of the first two checkpoints, allow either the program Peak would deploy for those hypothetical answers, or the leader itself. Maximize the number of recovered leaders at one unit, then at two, over feasible adaptive trees. Break ties by Peak. No other arm's transcript is visible. A simulated Peak tree is always feasible. Protection assumes the true program is an initial leader. Check byte equality with Peak or exact product equivalence for every actual Targeted deployment at both checkpoints.
* Myopic maximizes the number of recoverable leaders for just the current two-answer unit without protection, breaking ties by Peak. This is a strong schedule-aware control. At units three and later Targeted and Myopic use Peak. With a singleton program, directed policies use the V6 fallback. If the original leaders are refuted Targeted reverts to Peak.
* Exploration on development seeds 7001–7256 and hypothetical branches varied the screens, sensor order, menu availability, and protection of exact recoveries versus every deployment. Discarded variants include schedules conditioned on inferred bindings. The development archive uses 7001–7192. Pilot results motivated these panels. Report all failures.

## Decisions

Bind all checkpoints, select the strongest one-unit validation control by V6 rules on 768 pairs per familiar family, then open the locked set. Generate 5,120 new pairs per family across 22 families. Reject exact history reuse across prior campaigns, present splits and training. Score every tick of both histories. Average the [four new primary family](docs/v7-cohort.md) rates equally per seed. Save cases and report secondary families, reachable products, all methods, wins, ties and losses.

Use [the prior tests](docs/v5-stats.md) against Peak separately at one and two units. Require gains in all four families, a positive lower crossed 95% bound, at least 205 differing seeds, wins on at least 80% of differences, one-sided exact 95% conditional win lower bound above 50% and overall loss upper bound at most 5%. Strict instead requires 1,639 wins among all seeds and the same family and interval conditions. Require Scan and Fixture at both budgets for a replicated scheduled result. Require all seven panels for universality. One-unit promotion also requires 90% absolute, ten points gained, positive paired layout lower bound and at most two points lost per familiar family against Peak, Random and the validation winner.

Use 2,000 paired bootstrap draws with seed 70543921, resampling seeds, paired layouts within primary families, and both together. Intervals are pointwise. Re-expand duplicate table pairs before applying original seed weights. Verify from recorded answers, controller bytes and case outcomes with independent predictor and native checks. This is a finite synthetic test with a perfect hand-coded reference.
