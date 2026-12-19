# COUNTERPOINT V4 · Which questions matter when replay is scarce?

This local preregistration follows [V3](PROTOCOL-v3.md), where Weighted and Targeted each recovered 99 globally correct controllers in 100 seeds at 16 units. The V3 comparison and verdict stand. V4 retains the deterministic pending-edit semantics and paid supervision. Both the structural fit and question policy change. Separate controls isolate those changes. This is a constrained synthetic induction experiment.

## Decisions fixed before training the new panel

* **Consistency against the two original comparators** requires success at both 4 and 8 units against each of Weighted and Predictive. Each comparison requires at least 205 strict training-seed wins in 256 (80%), a strictly positive complete-pair gap in every new family and a strictly positive lower endpoint of the crossed two-sided 95% paired interval. Ties never count as wins.
* **Stronger promotion claim** additionally applies the previous thresholds at **4 units** against the validation winner, Weighted, Predictive and Random. Require at least 90% complete pairs across new families, a gain of at least 10 percentage points, positive lower layout-only bound, and at most 2 points loss separately on familiar and missing-value pairs. Each controller must fit 512 bytes. Native parity is separately required for deployment.
* Select the strongest of all eight controls at 4 units using pooled familiar and missing-value validation complete pairs, then both terminal answers, then configured order. Log every model digest through its seed checkpoint and bind the winner before generating fresh test histories.
* Record 1, 2, 4, 6, 8, 12, 16 and 32 unit snapshots from one nested path per method. Report intervals and consistency checks for every control at 1, 2, 4 and 8. Only the specified decisions above are confirmatory. Other comparisons, notably Matched vs Targeted, are diagnostic. Report all losses, the six historical generators, terminal answers and exact all-history equivalence. No test-based method selection, extensions or tuning.

## Intervention and strong controls

Use the same 18 access prefixes, three signature probes, response grammar, reset and state-preserving query assumptions as V3. Pay 153 shared terminal labels per training seed. Each unit purchases two more terminal answers. The 354 individually available coordinates, shuffled tie order, and original paired menu for Predictive are unchanged. Log every query, unique word count and input length. Match supervision and 476-byte deployed CPT1 tables. Search compute and training input lengths may differ.

The new fit considers **whole event updates**. From the three observed columns identify the binary channel. Enumerate identity, a constant write to any one channel, and all signed permutations of the other two channels. Permit unconditional operation or either polarity of a binary guard. Permit the binary output to stay unchanged, invert or become constant. Complement exchanges 1 and 2, preserving 3. Deduplicate complete transformations, keeping the greatest weight. Weight identity 64, a one-channel write 16, a guarded construction 4 and an unconditional construction 1. This yields 94 candidates per event in this domain. The first highest-weight rule consistent with all observations wins, using fixed generation order for ties. This strong, hand-designed task prior deliberately includes the true operation family. No event-specific mappings or test histories are provided to the learner.

**Targeted** scores only feasible probes. During question selection multiply weight by four for transformations that change data on one binary value only and replace that value with the other fixed value. For each possible reply simulate the deployment refit and compute how many of the 18 successor rows it would get wrong under each compatible transformation. A row counts once even when several channels differ. Maximize the reduction in this weighted expected loss, plus 0.01 times weighted Gini disagreement. Round to twelve decimals before seeded tie-breaking. Pay for the actual reply and filter this event's candidates. When all probes score zero the same fixed shuffle supplies remaining purchases. Acquisition weights do not change the deployment fit.

| Arm | Question choice | Fitted hypothesis |
|---|---|---|
| Targeted | Expected successor error reduction | Joint update |
| Weighted | Original V3 weighted Gini | Original conditional |
| Frontier | Original V3 Targeted | Original conditional |
| Predictive | Original paired shuffled edges | Original conditional |
| Random | Uniform individual coordinates | Original conditional |
| Joint | Weighted Gini on base joint weights | Joint update |
| Prior | Identical Random queries | V3 prior-ranked rules |
| Refit | Identical Weighted queries | Joint update |
| Matched | Weighted Gini with Targeted's acquisition weights | Joint update |

Refit isolates the contribution of changing the predictor at fixed Weighted questions. Comparing Targeted to Refit holds the predictor constant. Matched also holds the acquisition weights constant. Joint preserves the simpler alternative. A win against historical Weighted alone cannot establish superiority of risk scoring over Gini.

## Harder cases, controls and uncertainty

All decisions use the equally weighted mean over **relay, rearm, recovery and masked**. These are four new compositions. Each history has six active edits, sometimes an extra discriminating command, with deletion effects visible in at least one twin. Both histories must answer every tick correctly. See [family definitions](docs/v4-cohort.md). Evaluate 3,072 pairs in each of these families and in each of the six previously studied families using fresh keys, for 30,720 pairs. Verify exact-history disjointness across all V4 splits, V2 and V3 development, validation and test, and the shorter training words. The frozen reference is the attainable ceiling.

Use 2,000 bootstrap draws and seed 9146701. Resample whole paired layouts separately within each new family, preserving their joint outcomes across methods and seeds. The crossed interval also samples the 256 training seeds with replacement across all families. Report separate seed-only and layout-only intervals. Use linear percentiles. See [details](docs/v4-stats.md). These are generator-specific intervals. Diagnostic intervals have no simultaneous coverage claim.

## Development and execution

Development used seeds 4001 through 4064, exact product checks and familiar cases. Compared one-step correct-program gains, Gini, cross-event heuristics, simpler transformations and expected successor loss. Retain the latter with a consumption preference following improved one- and two-unit development recovery. Several joint methods reached the same ceiling by four. Protocol, scored source, settings and development receipt are frozen before the single registered training pass on seeds 20001 through 20256. Use three local CPU workers for training and up to three scoring threads. Reuse identical programs by byte equality. Seal answers, models, every case result and per-seed costs. Reuse only matching immutable checkpoints on interruption. A new invocation on a sealed directory only checks it. Verification replays recorded terminal answers, regenerates cases and recomputes results without tuning. This is local provenance, without external timestamp certification.
