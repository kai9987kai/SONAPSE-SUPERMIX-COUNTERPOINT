# SONAPSE × SUPERMIX COUNTERPOINT

## V11 · Does Targeted beat Guarded at one and two replays?

**Targeted passed all eight consistency checks against Guarded and Local on jobs with two write inspections.** The result repeated on 65,536 additional devices. With inspections removed, Pooled passed **5/8** against Guarded and **8/8** against Local. It raised all eight averages over Guarded. Most devices tied. No strict or promotion result passed.

[Compare matched jobs](demo/paired.html) · [Vary the inspection rate](demo/paired.html?buyer=targeted&peer=guarded&panel=pulse&length=single&budget=2&seed=801013&rate=97#mixture) · [Follow-up results](docs/pooled/results.md) · [Replay tick 130](demo/live.html?study=paired&buyer=targeted&length=double&archive=paired&inspect=parcel&pattern=7&checks=2&tick=130#v11=801005,2,guarded,pulse) · [Main study](demo/sentinel.html) · [Inspect a win](demo/live.html?workload=inspected&suite=long&archive=long-win-21-19#v11=401005,1,guarded,pulse) · [Inspect a loss](demo/live.html?workload=inspected&suite=long&archive=long-loss-17-11#v11=401229,1,guarded,pulse) · [Verdict](VERDICT-v11.md) · [Verify](docs/v11-audit.md) · [Reproduce](REPRODUCE.md)

| Main study · added accuracy against Guarded in percentage points | Pulse 1 | Pulse 2 | Blackout 1 | Blackout 2 |
|---|---:|---:|---:|---:|
| Two jobs with inspections | +0.050 | +0.103 | +0.089 | +2.253 |
| One job with inspections | +0.176 | +0.442 | +0.390 | +2.376 |

* The [new planner](docs/v11-planning.md) estimates which incomplete programs can finish the expected jobs. It chooses questions while keeping each exact Guarded and Local success at the original checkpoint under a trusted drawing. The same V5 predictor uses 840 weighted hypotheses and the first surviving maximum. Each replay still buys two new terminal answers. Each deployed program remains 476 bytes. Offline planning costs differ.
* The [registered benchmark](PROTOCOL-v11.md) covered 16,384 fresh seeds, 1,081,344 held-out pairs across 42 families, 17 schedules, ten buyers and four budgets. The [case viewer](docs/v11-viewer.md) includes matched seed selection, the paid questions, both disjoint repetitions, inspection-frequency controls and Live playback. Changing the inspection scripts reduced consistency against Guarded to 0/8 on Retry and 1/8 on Parity in an [exploratory transfer test](docs/v11-transfer-plan.md).
* The [paired replication](PROTOCOL-pooled.md) held the assignments fixed across 262,144 new pairs, each scored with and without checks. It used 20,000 paired resamples. With checks, Targeted's gains over Guarded ran from +0.0476 to +2.3372 points. Without them the new Pooled strategy passed five original conditions where Standard passed zero. [Follow one device](demo/paired.html?buyer=targeted&peer=guarded&panel=pulse&length=single&budget=2&seed=801013&profile=1#profiles) across the eight comparisons.
* For a known device and workload, see the [offline plans](READ-PLANS.md). The connected adapter accepts `fit(..., trusted_layout=True, workload="inspected")` or `workload="standard"` for the two main forecasts. Choose `workload="pooled"` for the zero-check follow-up on Pulse and Blackout at one and two replays. All older options and defaults remain available. [Compact evidence](READ-EVIDENCE.md) needs only Python 3.12.

## V10 · Does Targeted now pass the Local consistency test?

**Yes on Pulse and Blackout at one and two replays. All eight registered checks passed**, covering the new two-job benchmark and a separate replication on fresh V9 cases. On two jobs the clean-pair gains over Local were **+0.43 / +8.67 percentage points on Pulse** and **+0.40 / +10.32 on Blackout**. On these same samples [the earlier Guarded selector](docs/v10/guarded.csv) passed 3 of 8 against Local. Most seeds tied. The strict test and promotion criteria failed.

[Explore both tests](demo/balance.html) · [Watch a win](demo/live.html?archive=parcel-90007-1-win#v10=90007,1,local,pulse) · [Watch a loss](demo/live.html?archive=parcel-90054-1-loss#v10=90054,1,local,pulse) · [All 15 conditions](docs/v10/results.md) · [Ten examples](examples/v10/README.md) · [Offline question plans](READ-PLANS.md) · [Verdict](VERDICT-v10.md) · [Reproduce](REPRODUCE.md)

* The [new selector](docs/v10-planning.md) rehearses possible controllers on 16,384 unlabelled practice pairs. It keeps every exact Local success at both checkpoints on supported devices. At one replay its gains come entirely from better behavior when both controllers are still imperfect.
* Local and Targeted use the same predictor, two new answers per replay and the same 476-byte deployment. The rehearsal requires extra offline computation. [Registration](PROTOCOL-v10.md) covered 4,096 fresh seeds and 278,528 held-out pairs. The [new cases](docs/v10-cohort.md) require both histories to complete **two** jobs correctly.
* With a trusted setup, the [optional reader](READ-PLANS.md) lets you plan before connecting a device, resume from any answer prefix and export a controller after two or four answers. Loading a prepared plan needs only the Python standard library. See [measured planning costs](docs/v10-planning.md#planning-cost).
* [V9 Targeted](VERDICT-v9.md), labelled Guarded here, still led V10 by 3.61 points on Pulse at two replays. On the older Transfer family V10 trailed Local by 13.68 points there. V10 is opt-in through `fit(..., trusted_layout=True, balanced=True)`. Earlier defaults, [exact-only mode](docs/v9-exact.md), the [Live lab](demo/live.html) and all previous reports remain available. See [how to inspect the evidence](docs/v10-viewer.md).

## V9 · Can Targeted beat Local with the same predictor?

**Higher average accuracy on all seven reliable layouts at both budgets. No layout passed the consistency test at both.** On Pulse, Targeted gained 0.49 percentage points at one replay and 12.14 at two. On Blackout it gained 0.79 and 8.83 points. At one replay both lost accuracy on two of four new families. Blackout also had 204 losing seeds at two.

[Explore the results](demo/delta.html) · [Watch a win](demo/live.html?archive=curtain-70023-1-win#v9=70023,1,local,pulse) · [Watch a loss](demo/live.html?archive=curtain-70160-1-loss#v9=70160,1,local,pulse) · [Read the verdict](VERDICT-v9.md) · [Reproduce](REPRODUCE.md)

* The [selector](docs/v9-planning.md) keeps Local's exact successes on a valid diagram. It plans four paid answers and can change an imperfect controller to preserve more of the guarded edits. The predictor and 476-byte deployment are unchanged. Some changes hurt individual cases. The [optional conservative mode](docs/v9-exact.md) only permits exact repairs.
* The [registered experiment](PROTOCOL-v9.md) used 3,072 new seeds, 15 conditions and 215,040 held-out pairs in [30 families](docs/v9-cohort.md). The [viewer](docs/v9-viewer.md) separates partial improvements from exact recoveries and links to the Live lab.
* Existing application calls retain their previous policies. V8 Targeted still leads V9 on Ring at two replays. See the [direct comparison](docs/v9/legacy.csv), [behavior breakdown](runs/v9-behavior.json) and [independent checks](docs/v9-audit.md).

## V8 · Can Targeted beat Myopic with the same predictor?

**Yes on three reliable connector layouts.** At one replay Targeted gained **13.86, 14.25 and 18.00 percentage points** over Myopic on Ring, Tile and Paired. At two it gained **29.48, 30.61 and 30.68 points**. All six comparisons passed the registered consistency test with zero losing seeds. Most seeds tied, and the stricter test and promotion criteria failed.

[Explore the results](demo/apex.html) · [Watch a win](demo/live.html?archive=crossing-60001-1-win#v8=60001,1,myopic,ring) · [Watch a loss](demo/live.html?archive=crossing-60013-2-loss#v8=60013,2,myopic,stress) · [Full verdict](VERDICT-v8.md) · [Reproduce](REPRODUCE.md)

* The [planner](docs/v8-planning.md) uses a public drawing that limits the device to four possible wirings. Myopic ignores it. Both use the unchanged V5 predictor and 476-byte deployment, buying two answers per replay. On a supported device Targeted keeps Myopic's deployment or recovers the device exactly at both checkpoints.
* The [registered study](PROTOCOL-v8.md) used 2,560 fresh seeds and 159,744 unseen pairs. The [four new families](docs/v8-cohort.md) have identical correct actions until the final tick. The [viewer](docs/v8-viewer.md) exposes the drawing, all 24 leaders, the paid ledger and live playback.
* Local also exploits the drawing and led at one replay. Targeted led at two, reaching 100% on Ring and Tile. Without a drawing Targeted uses Myopic and tied on every V7 repeat. With an unreliable drawing it lost 4.76 points at two replays. The [independent checker](docs/v8-audit.md) and [all-mount analysis](docs/v8/bounds.json) cover the limits of this synthetic result.

### Using the planner without changing previous behavior

The [compatibility entry point](targeted_replay.py) keeps V7 on the original schedules. The [supplementary comparison](docs/v8/legacy.csv) found that using Myopic as a blanket fallback can lose 1.58 points on Open at two replays. Use the diagram-aware path only when the caller can certify that the registered geometry and public order describe its device.

~~~python
from targeted_replay import fit
from apex.replay import layout

# anchor(word) and device((state, port, probe)) are the existing terminal-answer callbacks.
models, ledger = fit(anchor, device, seed, [1, 2], "open", ["targeted"])

# Only for a known Ring installation matching layout(seed, "ring").
order = layout(seed, "ring")
models, ledger = fit(anchor, device, seed, [1, 2], "ring", ["targeted"], trusted_layout=True)
~~~

An untrusted connector defaults to V7 Cold on the supplied device. The benchmark reports the registered V8 policies separately, including the deliberately unreliable Stress case.

## V7 · Can Targeted beat Peak with the same predictor?

**Yes when flag readings are scheduled. The unrestricted comparisons tied.** On Scan, Targeted scored **60.33% vs 44.02%** at one replay and **94.54% vs 80.53%** at two. The fixed-sensor replication gained 23.93 and 23.78 percentage points. Most seeds tied. No seed lost to Peak. Both scheduled panels passed the registered consistency test. The stricter all-seed and promotion tests failed. The simpler Myopic planner beat Targeted by 1.48 points at one Scan replay and tied at two.

[Explore the results](demo/prism.html) · [Replay seed 50002](demo/live.html?archive=handoff-50002-1-win#v7=50002,1,peak,scan) · [Inspect a loss to Myopic](examples/v7/scan-loss/questions.csv) · [Full verdict](VERDICT-v7.md) · [Reproduce](REPRODUCE.md)

* Each replay buys two terminal replies. The [planner](docs/v7-planning.md) accounts for which measurements will be available later and protects Peak's predictions for each leading candidate. Both use the same V5 predictor and 476-byte controller format. This guarantee assumes a deterministic device from the leading family.
* The [registered test](PROTOCOL-v7.md) uses 2,048 seeds, seven conditions and 112,640 new pairs across 22 families. The four [harder primary families](docs/v7-cohort.md) require at least eight active edits and eight adjacent inactive attempts per history. Every tick of both histories must be correct.
* Follow all 24 leading assignments through each answer in [the inspector](docs/v7-viewer.md). Explore scheduled and unrestricted conditions, change the comparator, replay a held-out example or open the continuous [Live lab](demo/live.html#v7=50002,1,peak,scan). Earlier campaigns and dashboards remain available below.

## V6 · Can Targeted beat Entropy with the same predictor?

**Yes on the familiar and shuffled calibration tasks at both one and two replays.** With one initial reading per command, Targeted scored 40.08% versus 18.56% after one replay and 94.34% versus 67.87% after two. When four command bindings changed at random, the gains were 10.66 and 16.89 percentage points. These results passed the registered consistency test. Most seeds tied, so the historical 80% strict-win test failed.

[Explore five panels](demo/horizon.html) · [Try all 24 assignments](demo/decisions.html) · [Replay a loss](demo/live.html?archive=mirror-40745-1-loss#v6=40745,1,entropy,shuffled) · [Full verdict](VERDICT-v6.md) · [Reproduce](REPRODUCE.md)

* **Same predictor and information budget.** The [planner](docs/v6-planning.md) compares questions across two checkpoints and simulates which likely programs Entropy could recover. All methods receive two terminal replies per replay and deploy 476-byte controllers. The [audit](docs/v6-audit.md) independently reconstructs the selected programs and weighted choices.
* **Limits.** Without any device readings, Targeted trailed by 0.84 points at one replay and gained 41.72 at two. In a separate [identification analysis](docs/v6-ceiling.md), two answers can identify at most four of 24 equally weighted assignments. The simpler Peak control also reached that ceiling and the four-answer ceiling. All methods with directed questions reached 100% by four replays on the primary tasks.
* **Evidence.** The [protocol](PROTOCOL-v6.md), [scores](docs/v6/curve.csv), [per-seed results](docs/v6/entropy.csv), [binding breakdown](docs/v6/bindings.csv), [examples](examples/v6) and [sealed receipt](runs/v6/receipt.json) cover 1,024 seeds and 73,728 unseen pairs across 18 synthetic task families. The original V5 screens and every earlier dashboard remain available.

## V5 · The first two replays

**Targeted beat V4 Matched on average and never lost a seed total** across 512 new seeds at one and two replays. With the original 153 starting labels, Targeted reached 100% at both budgets. Matched reached 52.60% and 78.26%. Perfect Matched controllers forced enough ties that the historical 80% strict-win test failed. With 99 labels to start, Targeted won all 512 seeds at both budgets. Matched still solved some individual pairs that Targeted missed.

[Open the results](demo/pinpoint.html) · [Try the lean panel](demo/pinpoint.html#lean) · [Replay a loss](demo/live.html?archive=braid-30002-1-loss#v5=30002,1,matched,lean) · [Read the verdict](VERDICT-v5.md) · [Reproduce](REPRODUCE.md)

* **What changed?** The learner fits whole programs using a task-specific set of possible operations, then plans two questions together. A new weighted control with this same predictor tied in three comparisons and trailed by 2.86 points at one lean replay. The broader promotion test failed. The [verdict](VERDICT-v5.md) separates the effects of fitting and question choice.
* **Explore the evidence.** The [viewer guide](docs/v5-viewer.md) covers individual seeds, controller comparisons, paid questions and CSV exports. The [benchmark](docs/v5-cohort.md) contains 43,008 unseen pairs, including 12,288 long pairs across four new families. See [all seed totals](docs/v5/matched.csv), [the registration](PROTOCOL-v5.md), [the audit](docs/v5-audit.md) and [the receipt](runs/v5/receipt.json). The results apply to this finite synthetic task.

## V4 · Can Targeted beat Weighted early?

**Yes against the original Weighted.** On four new six-edit tasks, Targeted scored 100% at both four and eight replays. Weighted scored 5.53% and 10.15%. Targeted won 255 and 250 of the 256 seed comparisons respectively, with the rest tied. Both reached 100% at 32.

**The stronger control tied at four and eight.** Matched uses weighted disagreement with the same new predictor and acquisition weights. It scored higher on average at one and two replays. Targeted produced more controllers that were exact on every possible history at those two budgets. The broader promotion test failed.

[Explore all budgets](demo/focus.html) · [Open the V4 live lab](demo/live.html#v4=20003,4,weighted) · [Read the verdict](VERDICT-v4.md) · [Reproduce](REPRODUCE.md)

* **Compare the questions.** The new learner fits whole updates across memory slots and asks which paid reply could reduce the most next-state errors. In the [explorer](docs/v4-viewer.md), choose a seed and expand **Paid questions**. Compare the probes and download their replies. The 153 shared answers, two labels per replay and 476-byte deployed artifact are unchanged.
* **Inspect a failure.** Replay [a one-replay loss](demo/live.html?archive=recovery#v4=20003,1,matched), [a one-replay win](demo/live.html?archive=masked#v4=20030,1,matched) or [a win against Weighted](demo/live.html?archive=relay#v4=20003,4,weighted). Each link opens the actual archived test at the first mistake. The original live modes and all earlier editions remain available.
* **Audit.** The [registration](PROTOCOL-v4.md), [case definitions](docs/v4-cohort.md), [per-budget scores](docs/v4/curve.csv), [losing seeds and intervals](docs/v4/comparisons.csv), [shortest failures](docs/v4/witnesses.csv) and [sealed evidence](runs/v4/receipt.json) cover 30,720 unseen pairs, nine methods and eight budgets. All findings concern this finite synthetic task.

## V3 · Does Targeted consistently beat Predictive?

**Yes on the registered 100-seed test.** At 16 replay units, Targeted solved 99.27% of the hard pairs and the unchanged Predictive baseline solved 15.55%. Targeted won 98 seeds, tied two and lost none. It beat a shuffled control with the same expanded question menu on all 100 seeds. Another active method, Weighted, reached 99.32%. The experiment did not establish superiority over that method.

[Interactive V3 results](demo/frontier.html) · [Live V3 lab](demo/live.html#v3=10001,16,predictive) · [Decision and limitations](VERDICT-v3.md) · [Reproduce](REPRODUCE.md)

Each controller still fits in 476 bytes. The new training policy can spend its two labels on different questions and chooses them to disprove plausible early rules. The benchmark contains 12,288 fresh pairs in six tasks. Three shifts supply the 6,144 primary pairs, two familiar tasks check for regressions, and a new five-edit cascade tests a different sequence structure.

* **Compare.** Explore all 100 seeds, 11 methods, four budgets and 26,400 cell counts. Select a method and seed, then launch those exact tables in the [live lab](docs/v3-viewer.md).
* **Debug.** [Inspect the shortest failure on seed 10082](demo/live.html?example=peer#v3=10082,16,weighted) or load the archived [cascade example](examples/v3/weighted-win/pair.json) with **Open pair JSON** in the V3 lab. Compare it with a [Targeted win](examples/v3/targeted-win/pair.json). Both examples include the controllers and their paid questions in the same folder.
* **Verify.** Inspect the [registration](PROTOCOL-v3.md), [source freeze](configs/freeze-v3.json), [cases](docs/v3-cases.md), [uncertainty](docs/v3-statistics.md), [native replay](docs/v3-native.md), [contrasts](runs/v3/contrast.json) and [receipt](runs/v3/receipt.json). Both earlier editions and their results remain available below.

## V2 · Does targeted replay help when edits can be interrupted?

**Targeted solved 23.80% of the hard pairs. Predictive solved 13.54%.** With the same predictor and 185 labels per model, the average gain was 10.26 percentage points. Targeted led on five training seeds, tied on three and lost on two. Just two seeds drove 93.5% of the net gain. The registered 90% accuracy requirement was missed.

[Run the continuous lab](demo/live.html) · [Compare the eight methods](demo/challenge.html) · [Read the decision](VERDICT-v2.md) · [Reproduce both studies](REPRODUCE.md)

* **Watch or debug.** Open `demo/live.html` locally. Run fresh paired histories continuously, change the speed, pause at an error, test a custom sequence or search for a distinguishing continuation. Export a pair as JSON and reload it exactly. The [lab guide](docs/live.md) explains the controls and the rolling 100-pair window.
* **Inspect a win or a loss.** Open `demo/challenge.html`, choose a replay budget and click a seed. Filter by outcome and open the selected pair at the first error. The final-answer view jumps to the last tick. A separate search finds the shortest history on which each controller alone is correct. Export the selected scores as CSV.
* **Audit.** The [protocol](PROTOCOL-v2.md), [task](docs/v2-task.md), [18-state certificate](docs/v2-proof.md), [breakdowns](docs/v2-diagnostics.md), [native checks](docs/v2-native.md) and [sealed run](runs/v2/receipt.json) are local. The lab never trains on a live or archived example. V1 and v2 use different event vocabularies with the same binary header. Keep each table with its task.

## V1 · Original memory benchmark

**A nine-state controller fits in 242 bytes. The proposed advantage of targeted replay failed its preregistered test.** Both targeted replay and the strongest matched learner solved 576 of 576 unseen pairs on each of five seeds. They produced identical tables. A two-register rule and exact search solved the task too.

[Open the live offline demo](demo/index.html) · [Explore the results](demo/results.html) · [Read the verdict](VERDICT.md) · [Reproduce](REPRODUCE.md)

## Try the failure

Open `demo/index.html` directly in a browser. Both histories end with the same query. The controller remembers different writes through two ignored drafts and eight distractors. Click **Replay**, then **Merge memory states**. The second history now gives the wrong answer. Expand **Inspect controller bytes** to see the two bytes read at the current step. Nothing is written back.

**Results** opens a separate view of the sealed campaign. Switch between the two held-out compositions, compare controller sizes and select a failed case. That panel is playback of recorded inputs, first-error positions and final answers. The first page executes the actual [seed 11 table](runs/v1/11/targeted.cpt) in JavaScript. Neither page uses a server.

## Why keep the benchmark?

A six-state compression still got every final answerable pair right. It answered only **139 of 288** missing-information probes correctly. After `SET_A0`, asking for B exposes one failure in two inputs. The certificate shows why exactly preserving all possible histories takes nine states. Its [independent checker](tools/verify_witness.py) uses only Python's standard library.

~~~sh
python -I -S tools/verify_witness.py
python -I -S tools/audit_cases.py --run runs/v1
~~~

The second command checks the saved cases and replays every serialized table. Training and full neural replay need the [CPU environment](REPRODUCE.md). The prebuilt [Windows ARM64 runtime](runs/arm64/) has no Python dependency.

## Map of the experiment

| Question | Evidence |
|---|---|
| Exactly what could a controller see? | [Events and proof scope](docs/events.md), [generator](counterpoint/benchmark.py), [split manifest](data/manifest.json) |
| What was fixed in advance? | [Protocol](PROTOCOL.md), [settings](configs/protocol-v1.json), [source freeze](configs/freeze-v1.json), [execution ledger](LEDGER.md) |
| What did it learn? | [Training and replay](docs/method.md), [extraction](counterpoint/refine.py), [bounded synthesis](docs/synthesis.md) |
| How did each trial turn out? | [Scores by seed](docs/scores.md), [all cell counts](docs/cells.csv), [paired contrast](runs/v1/contrast.json), [receipt](runs/v1/receipt.json) |
| Can another process continue? | [C99 source](runtime/c99/controller.c), [encoding and restart](docs/runtime.md), [measurements](docs/footprint.md) |
| How does this relate to previous work? | [Prior art](docs/prior-art.md), [portfolio review](docs/PORTFOLIO.md), [pins and licenses](docs/portfolio.json) |

This is a local research prototype for deterministic synthetic streams. It uses supplied probes, supervised examples and explicit task conventions. It makes no priority, planning, general remapping or neural-host transfer claim. No portfolio code, model or dataset was bundled.
