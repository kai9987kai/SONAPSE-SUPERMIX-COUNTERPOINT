# How V11 spends four answers

[Protocol](../PROTOCOL-v11.md) · [Acquisition](../sentinel/replay.py) · [Fitted policy](../configs/sentinel-policy.json) · [Offline device reader](../READ-PLANS.md) · [Case viewer](v11-viewer.md)

## What can change with so little evidence?

A replay buys two terminal answers. Each answer tells us something about the meanings of four device ports. Some questions separate many hypotheses but leave the wrong one first in line. Others leave more hypotheses alive and put a better program first. If an exact solution is out of reach, the order can still affect whether a controller makes it through two demanding histories without a single mistake.

V11 changes the choice of questions. Every buyer starts from the same setup and runs the same V5 predictor. On the main schedules, 72 trusted answers leave 840 weighted hypotheses, including 24 tied leaders. A public diagram admits four possible port arrangements. This support is **only a planning assumption**. The predictor retains all hypotheses until paid answers eliminate them, then compiles the first surviving maximum in the original order. A correct diagram guarantees that a leading program survives. The Stress schedule deliberately breaks that guarantee about the diagram.

The answer budget is matched. The lengths of the questions, computer time and offline planning work can differ. Every deployed program is a 476-byte CPT1 table. A program matches the reference exactly only if a product search finds no reachable disagreement on any legal finite input. Tying the reference on one workload is weaker.

## A concrete decision

On development seed 27007 under Pulse, the shared setup left 840 candidates. Brackets mark the single command sent to the device. The intervening events have trusted meanings.

| Buyer | Question | Observed terminal answer | Hypotheses left |
|---|---|---|---:|
| Targeted | `SET_A0 SET_B1 ARM [CANCEL] QUERY_B` | RIGHT | 480 |
| Targeted | `SET_A1 SET_B0 ARM [CANCEL] SET_A0 FLIP_A QUERY_A` | LEFT | 120 |
| Guarded | `SET_A0 SET_B1 ARM [SWAP] QUERY_B` | LEFT | 240 |
| Guarded | `ARM [ARM] SET_A0 FLIP_A QUERY_A` | RIGHT | 160 |

Targeted won case 8,803 when Guarded first failed at tick 125 of 272. Guarded won case 8,802 when Targeted first failed at tick 130 of 264. Across this seed's 1,024 long pairs Guarded led 18 to 9. Both methods were exact at two replays on this seed. A single winning case would give a misleading impression of the one-replay result.

~~~sh
python -B -m tools.sentinel_case --run runs/v11-dev --seed 27007 --number 8803 --out build/explain-8803
python -B -m tools.sentinel_case --run runs/v11-dev --seed 27007 --number 8802 --out build/explain-8802
~~~

## Before seeing the device

1. Simulate Local and Guarded on every supported wiring. Keep the deployment reached after two answers and after four. A candidate plan must retain every exact Guarded recovery at its **original checkpoint on that wiring**. Guarded already keeps the corresponding Local successes. Exact successes cannot be traded between devices or budgets.
2. Use the [V10 search](../balance/replay.py) to enumerate reachable deployment maps under this constraint. Each node partitions the surviving programs by the answer to an available question. Combine compatible child maps at the node. This rules out choosing a different first question for each unknown wiring. Assemble both checkpoints on a single adaptive tree. Only its realized path costs device answers.
3. Express each hypothetical deployment relative to its true ports. The same 24 programs then describe every possible disagreement. Match the Local map, the Guarded map and the ordered list of feasible maps to the [public survey](../sentinel/survey.py). The survey covers 16,384 seeds from a separate range, simulating all four placements on nine reliable schedules. An unseen menu pattern defaults to Guarded. A panel with no drawing uses Myopic. If real evidence rules out every supported layout, the planner gives up the drawing and uses its existing fallback.
4. Select a feasible map with a fixed public draw from a fitted distribution. This draw is separate from placement. Questions use the original tie order and can only use the public menu and previous answers on this path. After four answers the established later-budget rule takes over. There is no extra device interrogation during selection.

### What the rehearsal estimates

The [practice generator](../sentinel/practice.py) uses 524,288 unlabelled histories. These form 262,144 contrasting pairs spread equally over value, guard choice, writing and location. Each calculation compares a possible deployment to a possible truth. There are no device responses, archived job outcomes or held-out labels in the rehearsal.

For a relative program let **P** be its full-pair agreement in one practice family, **S** its pooled single-history agreement, and **C** the fraction of the 32 register checks it completes. The estimates are

| Forecast | Short job | Long job |
|---|---:|---:|
| Targeted, expecting two checks | P × C² | S × P × C² |
| Standard, expecting none | P | S × P |

RESET isolates the components. Multiplication models independently selected components. Finite samples need not factor exactly. The practice checks omit the two trusted reads before the edit. All 768 combinations of the 24 programs and 32 complete check scripts agree with these shorter calculations on pass or fail. [Tests](../tests/test_sentinel_evidence.py) check the comparison. The [component analysis](../tools/sentinel_parts.py) reconstructs complete and failed cases using their actual components, including the first error location.

### Training a distribution over plans

A high mean can hide frequent small losses. The [linear program](../sentinel/optimize.py) uses the menu frequencies in the public survey, with uniform weights across the four supported placements. It chooses a probability per feasible map, summing to one in each context. Its primary floor is the minimum forecast improvement over the two controls, both checkpoints, both lengths and four practice families. Long gains get weight three. A small average-gain term resolves trade-offs. The training targets are at least 11.2% changed, 84% wins among changes and at most 3.7% losses. These are forecasts. They cannot certify the held-out result.

The fit initially rejects plans that lower Guarded's average on a given drawing at either checkpoint or length. The registered fallbacks can relax the forecast goal when it is infeasible. Level 1 keeps the Local coverage target but uses the Guarded mean with a double margin at two replays. Level 2 drops training coverage. All levels preserve exact solutions on supported placements. The fitted levels below come from the policy file. The only nonzero drawing allowance is one point at the first checkpoint for Standard on Pulse.

| Schedule | Survey contexts | Targeted level | Standard level |
|---|---:|---:|---:|
| Pulse | 25 | 0 | 1 |
| Blackout | 19 | 0 | 1 |
| Duplex | 42 | 0 | 1 |
| Rotary | 35 | 0 | 0 |
| Eclipse | 24 | 0 | 0 |
| Outage | 22 | 1 | 1 |
| Ring | 23 | 2 | 2 |
| Tile | 21 | 2 | 2 |
| Paired | 24 | 2 | 2 |

The fitted probabilities are rounded to millionths by largest remainder. Only 3 of the 25 Pulse contexts and 2 of 19 Blackout contexts use more than one map for Targeted. Mean is a comparison arm that picks the highest weighted average among exact-preserving options. It has no population constraints. See [all contrasts](v11/comparisons.csv) for both forecasts and the simpler rule against Guarded and Local.

## What even an ideal buyer could achieve

The [ceiling calculation](../tools/sentinel_limit.py) runs **after** sealing. It is a diagnostic. It gives a hypothetical buyer the true score of every controller on the suite and permits repeated questions. It does not require preservation of exact recoveries, an earlier checkpoint or other families. These advantages can only increase its options. The installed device stays unknown. Each fixed schedule and public menu has four possible placements.

1. At a terminal node deploy the first surviving maximum. Compare its suite score on each possible placement with the Guarded score on the same placement. Let W and L count wins and losses, with ties excluded.
2. At an earlier node, consider every possible question partition. Branches with no supported device have no weight. For each question, combine attainable counts from its answer branches by adding all compatible pairs of counts. Take the union over questions. This finite recursion includes every allowed adaptive buyer because each can choose exactly one question at a node. Repetition permits the same or more options than the actual budget rules.
3. Put D = W + L. For an 80% win share in expectation, the population totals require W ≥ 4L. For any h ≥ 0, the sum of D + h(W − 4L) then bounds the sum of D from above. Maximize each menu's contribution separately and divide by four times the number of menus. Minimize that bound over h. A sum of maxima of affine functions is piecewise linear, so zero and the nonnegative line crossings suffice. The implementation uses rational arithmetic for this bound. A randomized buyer averages over the same possible outcomes and cannot exceed it.
4. On **independent uniform orientations** a finite set of devices can depart from the population. Meeting both 10% coverage and 80% wins implies W − L ≥ ceil(0.6 × ceil(0.1 × N)) over N devices. At each tested t ≥ 0 take the maximum of (W × exp(t) + L × exp(−t) + 4 − W − L) / 4 for each menu. Multiply those factors and divide by exp(t times the required net count). Markov's inequality gives an upper bound on the chance of meeting this necessary condition. The report gives the smallest computed log10 bound. This numerical sensitivity check depends on the stated independence assumption.

These are bounds on a buyer using only the legal observations under the same predictor. The released simulator is deterministic. The public seed is an experiment identifier. A program that reconstructs the hidden assignment from the simulator seed would violate the acquisition contract. The bounds cannot rule out a lucky fixed assignment, a different connector or a changed predictor. Meeting the ceiling also does not guarantee gains on each family.

## Deployment cost

The [development measurements](v11/prepared-before-pooled.json) cover 2,304 plans, one per seed and supported schedule. Each plan stores both paths from the same 72 setup answers. The median plan was 4,765 bytes and the largest was 6,712 bytes, separate from the 476-byte deployment. Median warm preparation was 13.34 ms. Loading and checking a path took a median 2.04 ms and following all five prefixes took 15.7 microseconds. These are host timings for a local Python process. They exclude device latency, public practice generation and the offline optimizer. The [reader](../prepared_sentinel.py) needs only the Python standard library to consume an existing plan. A [second pass](v11/prepared.json) after integrating the Pooled option reproduced every recorded plan and controller count and the same aggregate digest. Only the adapter hash and host timings changed.

### Mean score versus the share of wins

The [score bounds](../tools/sentinel_limit.py) offer two further diagnostics on the uniformly weighted placements. Both know the sealed workload counts. The relaxed calculation maximizes the sum of complete pairs over the active truths at each leaf and the sum over the answer branches at each earlier question. It optimizes one suite and one budget at a time. The protected calculation enumerates the four-question deployments that preserve exact Guarded recoveries at both checkpoints. It reports the maximum for each budget and a separate maximum for the sum of the two. The same adaptive tree has to supply both terms of that sum.

A few very large gains and many small losses can lift the mean while missing the win-share rule. A higher score ceiling therefore says little about how often improvements can occur. In the [ceiling file](v11/ceiling.json), divide each integer score by `seed_placement_pairs` for an accuracy and divide `joint_sum` by twice that denominator for the mean across both budgets. Accuracy ceilings vary by suite. The maximizing questions are never used to acquire answers.

### Independent check of the opportunity bound

[The second calculation](../tools/sentinel_frontier.py) starts with the production predictor's tie order. It reconstructs each leader's vote by applying the probe in physical coordinates to the separate state machine. Recursion over answer groups builds the complete four-entry vector of deployments on each possible public drawing. Each branch chooses a single question for the surviving alternatives. The union of these vectors recovers the possible win and loss counts, the maximum number of exact placements and the relaxed accuracy ceiling. These must match the first calculation on every schedule, suite and budget.

For a further check, let x give the mass assigned to each option, constrained so the masses in each group sum to its observed frequency. Vectors w, l and d contain the win, loss and change fractions of the four orientations. A linear program maximizes d·x subject to w·x ≥ 4 l·x. The answer must agree with the rational bound within 10⁻¹⁰. A second program maximizes the share of wins under a 10% minimum change rate. Use y = x / (d·x) and t = 1 / (d·x). Group totals of y become the group frequencies multiplied by t. Enforce d·y = 1 and 1 ≤ t ≤ 10. Maximize w·y. These are [optimistic upper bounds](v11/frontier.json) on a mixture of possible decisions, conditional on evenly weighted orientations. The questions that achieve them need not preserve every exact solution or meet the other consistency criteria.

### Which tests are compatible?

The separate [joint calculation](v11/joint.json) is post hoc. Its purpose is to diagnose a miss. It cannot provide a deployment. Use every feasible four-question decision tree that preserves each exact Guarded success at the original checkpoint. For a fixed drawing and timetable, combine identical menus with the same Guarded and Local deployments. Weigh the four hidden placements equally, and allow different menus to randomize. Each mixture must use the same tree for both budgets and job lengths. All scores come from the sealed case totals.

For each subset of the four tests on a schedule, require a positive mean gain in all four families of each requested test. Also require changed mass ≥ 10%, wins ≥ 4 × losses and losses ≤ 5%. Run once with Guarded alone and again requiring all four Local comparisons as well. These are necessary population conditions. This optimistic calculation omits sampling uncertainty and allows knowledge of all workload scores. A feasible setting does not imply that a real buyer will pass.

[The solver](../tools/sentinel_joint.py) maximizes the minimum margin among those conditions. It checks witnesses and upper bounds with integers. Each column of the margin matrix is scaled by 80 times the number of pairs in a family. Four equally likely orientations supply the denominator four and 20 clears all fractional thresholds. Conditional mixtures and the nonnegative multipliers are rounded to integers summing to 2²². For each group, take the maximum multiplier-weighted sum across the available plans. Sum these maxima with their group frequencies. This bounds the minimum margin because a weighted average is at least the minimum, and a mixture cannot exceed its best component. A negative upper bound excludes the subset. Zero also excludes it if any strictly positive family constraint has a positive multiplier. The saved nonzero multipliers permit a fresh check. Only conclusions that survive integer rounding are asserted.

Under these assumptions, of the eight original comparisons against Guarded, at most six can meet the expected conditions together. Keeping all eight Local comparisons lowers the upper bound to **five**. Pulse has room for one of four, the two-job test at one replay. Blackout has room for four. The inspected jobs allow all eight. This is a conditional bound over the menus of this study. It makes no guarantee about other workloads, new menus or a particular random draw of devices.

### Rechecking the limits on fresh menus

[The follow-up diagnostic](pooled/bounds.json) repeats these calculations on the second study. It uses every public menu and every supported orientation for Guarded, Targeted, Pooled and Local. It independently reconstructs the complete win and loss options, relaxed score and maximum number of exact deployments for each budget. The same integer check on joint feasibility covers all 15 nonempty subsets of each schedule's four comparisons. The solver sees scores **only after sealing**. The study never uses a plan from this calculation. The conditional limit may change with the cases and menu frequencies.

### Can one plan safely cover both workloads?

The same [follow-up analysis](../tools/pooled_opportunity.py) adds a shared-plan check. A buyer must choose a single observation tree before it learns whether the job has inspections. Keep the same four legal paid answers, exact Guarded protections and first surviving predictor maximum. Start with the necessary conditions on both inspected lengths and both replay budgets against Guarded. Then add the same conditions against Local, first on checked jobs only and finally on the originals too. In each case ask whether the buyer can also avoid losing **average** complete pairs against Guarded at all four original checkpoints. This last condition is weaker than the consistency gate.

Each of the four new columns is the equal average of the integer gains in the four original families. Suppose an integer certificate has upper sum U below zero and puts total weight A on these four columns. For any policy satisfying the other necessary conditions, every other term has nonnegative contribution. The smallest original mean gain is therefore at most U divided by A, by the number of public menus and by the column scale of 80 times the family size. The [report](pooled/bounds.json) saves numerator and denominator in `worst_original_gain_upper` when the checked constraints are open and this bound is negative. A small [worked test](../tests/test_pooled_evidence.py) has a known one-point loss. This bound concerns the worst of four comparisons. It does not predict the outcome of a particular device or tell us which job will lose.

### Checking the bounds from controller bytes

The [standalone verifier](../tools/pooled_certificates.py) runs with standard Python. It reads the reference controller and the four placement rows for each menu. It derives the possible terminal responses over all 24 leading wirings from the controller bytes. An answer partitions those 24 hypotheses, including the ones outside the drawing. On each supported branch the predictor selects the earliest surviving leader in V5 order. At checkpoints two and four the verifier records the deployed program in canonical command order. Its search composes child maps only across branches of a **single** shared question. It allows repeated probes and an uninformative split, so an exclusion still applies to the more restrictive live menu.

For the joint limits it additionally discards plans that lose an exact Guarded recovery on any supported branch at the same checkpoint. It checks that Guarded preserved the exact Local deployments and that the archived proposed maps are reachable. The [certificate record](pooled/certificates.json) contains 120 checked upper bounds for the main study and 132 for the matched follow-up, plus the results of expanding the actual policies on every orientation. This check verifies the upper witnesses. It does not claim every open case is attainable. Both studies supplied their own sealed per-program complete counts and menu records. The full purchase audits check the archived controls separately.

#### An easier problem for the buyer on Pulse 2

Drop the one-replay and exact protections entirely. Hold a set of public menus and the job scores fixed. Tell the planner the scores, allow a different adaptive strategy on every menu and average uniformly over the four possible hidden orientations of each menu. Group the possible strategies for each menu by their win and loss counts `(w,l)` against Guarded. Write `d = w+l`. The following two bounds use only those small integer counts. There are `n` menus.

* To win at least 80% of changes in expectation requires the sum of `w−4l` to be nonnegative. For any nonnegative `h`, maximize `d+h(w−4l)` on each menu, sum and divide by `4n`. Taking the smallest value over zero and the nonnegative breakpoints of these lines gives an upper bound on the fraction that can change.
* For any slope `p`, sum the menu maxima of `w−pd` to obtain `M(p)`. This sum is nonnegative because choosing Guarded itself gives zero. At 10% or more changes in expectation, the share of wins is at most `p+10 M(p)/(4n)`. The verifier tests rational intersections and the two endpoints. Both bounds permit randomized choices.

For each length the first calculation gives `6235/196608` (3.171%) on the main menus and `23785/786432` (3.024%) on the follow-up. The second gives `39003/65536` (59.514%) and `154857/262144` (59.073%). Both are incompatible with jointly attaining 10% changes and 80% wins on those expected counts. In the [follow-up](pooled/results.md) the installed Pooled buyer changed 917 of 65,536 devices on each original Pulse 2 comparison.

#### Could random placements get lucky?

This separate thought experiment assumes **independent uniform orientations**, including independence from the planner's random choices. Keep the public menus, scores and strategy fixed before the placements. Include all within-device branches on paid answers. For a sampled set to pass coverage and share, total wins minus losses must be at least `t = ceil(3 ceil(n/10) / 5)`. For a rational `x > 1`, the chance that this happens is bounded above by

~~~text
x^(-t) times the product over menus of
max over (w,l) of [w x + l/x + 4 − w − l] / 4.
~~~

Each factor bounds the mean of `x` raised to that device's signed outcome. Independence lets us multiply those bounds. On success the corresponding power of the total is at least `x^t`. The checker verifies the inequality with integer products after a numerical search supplies a candidate fraction. With `x = 85/78` the bound is at most 10⁻¹² in the first study. With `95/87` it is at most 10⁻⁵² on the fresh menus. Each bound concerns one original length at two replays. The two lengths share placements. Do not multiply their bounds together.

These calculations are conditional on the observed menus, jobs, predictor and allowed interface. They describe the specified random placement model. They are neither measured frequencies nor a claim of independence for the particular deterministic seed generator. Choosing strategies after learning hidden placements, obtaining more information or changing the pilot assumptions can invalidate the argument. They do not bound other workloads.
