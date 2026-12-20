# Reproduction and resumption

## V11 · Guarded at one and two replays

Use the project root, CPython 3.12.10 and LF endings. Keep every earlier sealed run. NumPy 2.4.3 is needed for campaign replay and the offline audits. The public policy refit also uses SciPy 1.17.1. See [environment pins](requirements-v11.txt), the [registration](configs/freeze-v11.json), [test design](PROTOCOL-v11.md) and [additional checks](docs/v11-diagnostic-plan.md). For a compact summary with the standard library alone, run the following.

~~~sh
python -B -S -m tools.sentinel_summary --progress
python -B -S -m tools.sentinel_summary
python -B -S -m tools.sentinel_summary --peer local
python -B -S -m tools.sentinel_summary --all --json
~~~

During a running experiment, use only the progress command. It reports saved checkpoint and pair counts without opening scores. It cannot tell if a process is currently active. For a sealed study the ordinary summary checks selected file digests, paired means, seed counts and family differences. It reads the archived intervals. Use `--sha256` with the expected digest of `runs/v11/receipt.json` to pin the run. Full verification reconstructs the question plans from the public setup, consumes the recorded answers in order, regenerates all validation and held-out cases and repeats the paired analysis.

~~~sh
python -B -u -m tools.train_sentinel --verify
python -B -u -m sentinel verify --run runs/v11-dev
python -B -u -m sentinel verify --run runs/v11
python -B -m unittest discover -s tests
~~~

An interrupted acquisition resumes with `python -B -u -m sentinel run --out runs/v11`. A sealed run is checked and left intact by that command. To repeat the experiment separately, use `python -B -u -m sentinel develop --out build/second-dev` or `python -B -u -m sentinel run --out build/second-run`. Timing, chronology and receipt hashes can change across copies. The public parameters, selected questions, saved device outputs and scores should agree. Repeating the registered draws cannot generate a new holdout. Leave the original policy, development receipt and freeze intact.

### Independent checks

Use a fresh output directory outside the run. Each audit checks the archive manifest. The independent reconstruction checks the legal public trees, all purchases and product identities. The continuity check calls the V9 and V10 implementations themselves. The input check parses the task grammar and checks for overlap with earlier studies and rehearsals. Component replay checks the first failure and terminal action for each member. No extra labels from the installed devices enter any planner.

~~~sh
python -B -u -m tools.audit_sentinel --run runs/v11 --out build/check-v11/audit.json --workers 2
python -B -u -m tools.sentinel_continuity --run runs/v11 --out build/check-v11/continuity.json --workers 2
python -B -u -m tools.sentinel_inputs --run runs/v11 --out build/check-v11/inputs.json
python -B -u -m tools.sentinel_parts --run runs/v11 --out build/check-v11
python -B -u -m tools.sentinel_mounts --out build/check-v11/placements.bin.gz --workers 2
python -B -u -m tools.sentinel_field --run runs/v11 --placements build/check-v11/placements.bin.gz --out build/check-v11/field.json --workers 2
python -B -u -m tools.sentinel_transfer --run runs/v11 --parts build/check-v11/parts.json --out build/check-v11
python -B -u -m tools.sentinel_limit --run runs/v11 --placements build/check-v11/placements.bin.gz --out build/check-v11/ceiling.json
python -B -u -m tools.sentinel_frontier --run runs/v11 --placements build/check-v11/placements.bin.gz --ceiling build/check-v11/ceiling.json --out build/check-v11/frontier.json
python -B -u -m tools.sentinel_joint --run runs/v11 --placements build/check-v11/placements.bin.gz --out build/check-v11/joint.json
python -B -u -m tools.sentinel_robustness --run runs/v11 --out build/check-v11
python -B -u -m tools.report_sentinel --run runs/v11 --out build/check-v11
python -B -u -m tools.check_sentinel_plans --out build/check-v11/prepared.json
~~~

The [inspection transfer](docs/v11-transfer-plan.md) integrates the optional checks over each observed job. The field test replays every trusted installation with the portable plan reader, then exercises all public placements on the six timed schedules. Both compare against the sealed deployments. The placement generator can run before the case scores exist. It uses all four public hypotheses. The ceiling calculation uses sealed scores and compares each installed branch with the stored program IDs. Only the former is independent of those scores. For a development check, replace the run path with `runs/v11-dev` and give `--dev` to the placement generator. The prepared-plan timing check always uses the development devices. Compare its table hashes and counts. Host timings vary.

The C99 path requires the local [18-state builds](docs/v2-native.md). The full project includes the pinned Windows ARM64 and x64 builds with their manifests. Run them on a compatible host. The checker verifies source, fixture, program and decoder hashes before starting a native process.

~~~sh
python -B -u -m tools.native_sentinel --run runs/v11 --native runs/v2-arm64 --out build/check-v11/arm64.json --workers 1
python -B -u -m tools.native_sentinel --run runs/v11 --native runs/v2-x64 --out build/check-v11/x64.json --workers 1
~~~

### Viewer, exports and offline field use

Open [the comparison](demo/sentinel.html) from the included demo or serve the demo with `python -B -m http.server 8794 --bind 127.0.0.1 --directory demo`. The following commands rebuild the three generated data files locally and compare them with the archive using Node. To view the rebuilt copy, place the other files from `demo` in that directory. Node uses the checked-in reader code when checking a data-only directory.

~~~sh
python -B -u -m tools.publish_local_v11 --run runs/v11 --demo build/check-v11/site --limits build/check-v11/ceiling.json --replication build/check-v11/replication.json --parts build/check-v11/parts.json --frontier build/check-v11/frontier.json
node tools/sentinel_browser_check.cjs runs/v11 build/check-v11/site --parts build/check-v11/parts.json
python -B -m tools.sentinel_case --seed 401001 --suite long --panel pulse --peer guarded --budget 1 --number 557057 --out build/check-v11/first-dispatch
~~~

To regenerate the first examples on a fresh path, run `python -B -m tools.sentinel_examples --out build/check-v11/examples`. Check the supplied exports with `python -B -m tools.sentinel_examples --out examples/v11/replays --verify`.

The first inspected pair follows 557,056 pairs on the existing families. To check an export round trip, append its output directory to the Node command. See [interactive playback](docs/v11-viewer.md), [device plans](READ-PLANS.md) and [planning assumptions](docs/v11-planning.md) for the difference between canonical scoring and a field installation.

For a regression check on Live, compare the extended engine with the original file from commit `be6dae7`. The archived fixture is pinned to the Git blob. The checker visits every stored case and 24 deterministic practice cases per panel, including V2 and V3 practice. It compares events, states, outputs, first errors and summaries.

~~~sh
node tools/sentinel_legacy.cjs tests/fixtures/live-engine-v10.js docs/v11/legacy.json
~~~

### Matched inspection follow-up

The [second registration](configs/freeze-pooled.json) covers a separate 512-device pilot and 65,536 fresh devices. The [protocol](PROTOCOL-pooled.md) fixes all seven buyers, four paid answers and all eight decision checks per workload type and comparator. A complete run or verification needs the V2 through V11 archives in place, including the V11 pilot and both public forecasts. Keep the working directory at the project root.

~~~sh
python -B -S -m tools.pooled_summary --progress
python -B -S -m tools.pooled_summary
python -B -S -m tools.pooled_summary --peer local
python -B -S -m tools.pooled_summary --buyer standard
python -B -u -m pooled.design --verify
python -B -u -m pooled verify --out runs/pooled-dev --workers 1
python -B -u -m pooled verify --out runs/pooled --workers 2
~~~

The progress command checks checkpoint names without reading scores. The other summaries read a sealed study. To resume an interrupted study use `python -B -u -m pooled run --out runs/pooled --workers 2`. To repeat on the same draws in another folder, replace the output directory with a fresh path. The independent checks below use the original registered archives. The Windows commands for C99 need the two original native builds.

~~~sh
python -B -u -m tools.audit_pooled buyers --run runs/pooled --out build/check-paired/buyers.json --workers 2
python -B -u -m tools.audit_pooled jobs --run runs/pooled --out build/check-paired/jobs.json
python -B -u -m tools.audit_pooled intervals --run runs/pooled --out build/check-paired/intervals.json
python -B -u -m tools.audit_pooled native --run runs/pooled --native runs/v2-arm64 --out build/check-paired/arm64.json
python -B -u -m tools.audit_pooled native --run runs/pooled --native runs/v2-x64 --out build/check-paired/x64.json
python -B -u -m tools.pooled_opportunity --run runs/pooled --out build/check-paired/bounds.json --placements build/check-paired/placements.bin.gz
python -B -S -m tools.pooled_certificates
python -B -S -m tools.pooled_summary --overlap
python -B -S -m tools.pooled_sensitivity
python -B -m tools.pooled_reorientation
python -B -m tools.pooled_adapter
python -B -u -m tools.pooled_draws
python -B -S -m tools.pooled_mixture --verify
python -B -S -m tools.pooled_mixture --rate 85 --peer both
python -B -u -m tools.pooled_rate_search --out build/check-paired/rate-bound.json
python -B -S -m tools.pooled_rate_bound --input build/check-paired/rate-bound.json
python -B -S -m tools.pooled_rate_bound
node tools/paired_rates_check.cjs runs/pooled docs/pooled demo runs/pooled-mixture.bin.gz docs/pooled/rates.json
python -B -u -m tools.pooled_stability --run runs/pooled --out build/check-paired/stability.json
python -B -u -m tools.pooled_field --run runs/pooled --out build/check-paired/field.json --workers 2
python -B -u -m tools.pooled_report --run runs/pooled --out build/check-paired --demo build/check-paired/demo
python -B -u -m tools.pooled_report --run runs/pooled --out docs/pooled --demo demo --verify
node tools/paired_browser_check.cjs runs/pooled build/check-paired build/check-paired/demo build/check-paired/browser.json
python -B -u -m tools.pooled_examples --run runs/pooled --out build/check-paired/demo/paired-examples.js
python -B -u -m tools.pooled_examples --run runs/pooled --out demo/paired-examples.js --verify
node tools/paired_traces_check.cjs runs/pooled build/check-paired/demo build/check-paired/traces.json
node tools/paired_live_check.cjs runs/pooled build/check-paired/demo build/check-paired/live.json
~~~

The [paired diagnostics](docs/pooled-diagnostics.md) use the same joint draws for both inspection settings. The [additional sensitivity analysis](docs/pooled-stability-plan.md) recalculates wins, ties and losses in each of those draws before checking the five device and family criteria. The sensitivity, placement and binomial checks use the pinned SciPy version. The buyer checker recalculates charges and decisions from packed purchase records. The interval checker uses sorted byte vectors and an independent binomial inversion. Both native builds must reproduce the aggregate scores, individual action decisions and error offsets, with identical trace digests. The paired playback check reads every deployment and paid question. It verifies all 4,608 outcome tables against individual archived outcomes and reruns all 24 controllers on every example with and without checks. The field reader follows every recorded answer and every supported hypothetical branch. The adapter check uses both schedules on the entire pilot and the two endpoint devices of every held-out block. The draw checker rebuilds the complete joint draw matrix and checks all 256 intervals. The [compact reader](READ-EVIDENCE.md) reconstructs archived counts and decisions, checks the placement bounds and can recompute the [inspection-rate analysis](docs/pooled-mixture-plan.md) from the saved matrix. For offline use, see the [Pooled plan](READ-PLANS.md).

### Extract a matched case

Use the full project for archive access. These commands compare the bundled exports with the study and replay every CSV row in the same player as the browser. Omit `--verify` and choose a fresh directory to save another pair. Omit both `--out` and `--verify` to print a summary. For an independent receipt check pass the expected digest with `--sha256`.

~~~sh
python -B -S -m tools.pooled_case --seed 801005 --panel pulse --budget 2 --family parcel --pair 129 --verify --out examples/v11/paired/parcel-129
python -B -S -m tools.pooled_case --seed 866536 --panel blackout --budget 1 --buyer pooled --peer local --family phantom --pair 32768 --verify --out examples/v11/paired/phantom-32768
node tools/paired_case_check.cjs
~~~

The CLI uses one-based pair numbers. The [viewer instructions](docs/v11-viewer.md#open-any-of-the-262144-matched-pairs) describe the files. The Node check accepts one or more custom locked export folders as arguments. Choose the production receipt for those exports. The Live data in this checkout come from that study.

### Evidence integrity

The standalone certificate command checks both supplied archives. It replays every conditional upper bound using integer arithmetic, including the rational coverage and win-share limits on the original Pulse jobs. It reads the aggregate count and placement files. It needs no solver and no new evaluation. The [installation sensitivity](docs/pooled-sensitivity.md) reader takes the same files plus the installed IDs. The second orientation checker needs NumPy and SciPy. It matches the installed branches from the controller bytes assigned by ID, then checks the smallest change and the previous step separately.

Use `python -B -S -m tools.check_sentinel_release` on the supplied files. This checks the index against the registered sources, summaries, audits, native traces, examples, viewer and field reader. Include `--full` to rehash every member of the two V11 and two follow-up archives, or `--sha256` with a trusted copy of the index digest. File integrity and the recalculation of the results are separate checks. For recalculation use the commands above.

### Offline copies

From a Git checkout, run the following commands with a new output directory. The packager reads a committed tree and rejects modified, missing, extra or duplicate entries. It checks all local HTML links in the demo, and exercises three field readers in isolation on 20 answer prefixes. Use `--part reader`, `--part demo`, `--part evidence` or `--part full` for one archive. The [compact evidence copy](READ-EVIDENCE.md) is checked in an empty directory without site packages. Use `--revision` to name the original commit when verifying from a later checkout. The ZIP comment gives the source revision. Compare each ZIP with the accompanying SHA-256 file before extracting.

~~~sh
python -B -S -m tools.package_sentinel --out build/check-v11/zips
python -B -S -m tools.package_sentinel --out build/check-v11/zips --verify
~~~

## V10 · Two-job and V9 consistency tests against Local

Run the commands from the project root with CPython 3.12.10, NumPy 2.4.3 and LF endings. Keep the prior receipts and runs. [Registration](configs/freeze-v10.json) binds the [protocol](PROTOCOL-v10.md), configuration, previous receipts, acquisition and scoring code, task specification and development receipt. A sealed directory is read-only to these commands. Verification reconstructs the four-answer plans from the public setup, replays all paid answers, checks every CPT1 table, regenerates the splits and recomputes statistics. The [independent audit](docs/v10-audit.md) is a separate implementation.

~~~sh
python -B -m balance run --out runs/v10
python -B -m balance verify --run runs/v10
python -B -m balance verify --run runs/v10-dev
python -B -m tools.balance_practice
python -B -m tools.audit_balance --run runs/v10
python -B -m tools.explain_balance --panel pulse --seed 11004
python -B -m unittest discover -s tests
python -B -m tools.check_balance
python -B -m tools.balance_examples --verify examples/v10
python -B -m tools.balance_examples --live examples/v10
~~~

To make separate copies, use `python -B -m balance develop --out build/v10-dev` and `python -B -m balance run --out build/v10-repeat`. A partial run resumes in its existing directory with the identical command. These are copies of the registered experiment. Use a fresh registration and fresh holdout for another hypothesis. When rebuilding the interface, give the bundle writer a copy of the demo folder. Only its two generated files change. Native parity requires the existing verified [C99 builds](docs/v2-native.md). The browser checker uses Playwright with offline Chromium.

~~~sh
python -B -m tools.balance_summary --run runs/v10 --all --out build/v10-results.md
python -B -m tools.balance_report --run runs/v10 --out build/v10-report
python -B -m tools.balance_jobs --run runs/v10 --out build/v10-jobs.csv
python -B -m tools.balance_previous --run runs/v10 --out build/v10-guarded.csv
python -B -m tools.balance_mounts --run runs/v10 --out build/v10-mounts.csv
python -B -m tools.balance_overlap --run runs/v10 --out build/v10-overlap.json
python -B -m tools.balance_cost --out build/v10-cost.json
python -B -m tools.check_prepared --out build/v10-prepared.json
python -B -m tools.balance_behavior --run runs/v10 --out build/v10-behavior.json
python -B -m tools.publish_local_v10 --run runs/v10 --demo build/v10-demo
python -B -m tools.native_balance --native runs/v2-arm64 --run runs/v10 --out build/v10-arm64.json
python -B -m tools.native_balance --native runs/v2-x64 --run runs/v10 --out build/v10-x64.json
python -B -m tools.balance_export --panel pulse --seed 90001 --budget 1 --peer local --cell parcel --pair 1 --out build/v10-example
~~~

For a quick read, `python -B -m tools.balance_summary` checks the selected file digests and prints only the eight required results. The [all-mount analysis](docs/v10-sensitivity.md) uses existing program scores on all four hypothetical devices at each public order. `tools.balance_cost` measures standalone fits from development transcripts in fresh processes. It should reproduce the deployment checksums. Wall times and whole-process memory vary. The [optional reader](READ-PLANS.md) can export physical CPT1 tables with site packages disabled. The [reader check](tools/check_prepared.py) uses the full project to compare every development plan with its original fit. Peak memory uses the optional Windows `psutil` counter if present. Use `--workers 1` with each native checker to reduce temporary storage. Run large checks in sequence on a memory-constrained machine.

Open [V10](demo/balance.html) or the [replication](demo/balance.html?suite=replication) directly. For HTTP, start `python -m http.server 8794 --bind 127.0.0.1 --directory demo` once and visit [the dashboard](http://127.0.0.1:8794/balance.html). See the [viewer guide](docs/v10-viewer.md) and [planner API](docs/v10-planning.md).

## V9 · Targeted and Local on the same devices

Use CPython 3.12.10 and NumPy 2.4.3 from the project root with LF endings. The [registration](configs/freeze-v9.json) binds the [protocol](PROTOCOL-v9.md), all scored sources, prior campaign receipts and the development receipt. Keep all earlier campaigns in place. The run command on the sealed directory checks its integrity. Verification reconstructs the training paths from recorded answers, recompiles every controller and regenerates every split, action score, interval and decision. The [separate audit](docs/v9-audit.md) also enumerates all four possible mounts for every diagram.

~~~sh
python -B -m delta run --out runs/v9
python -B -m delta verify --run runs/v9
python -B -m delta verify --run runs/v9-dev
python -B tools/audit_delta.py --run runs/v9
python -B -m tools.delta_bounds
python -B -m unittest discover -s tests
python -B -m tools.check_delta
~~~

For separate copies use `python -B -m delta develop --out build/v9-dev` and `python -B -m delta run --out build/v9-repeat`. Resume partial output by repeating the same command. Those copies use the same cases. A new hypothesis needs a fresh registration and held-out histories.

Open [V9](demo/delta.html) directly or run `python -m http.server 8794 --bind 127.0.0.1 --directory demo` and visit [the local dashboard](http://127.0.0.1:8794/delta.html). See the [viewer guide](docs/v9-viewer.md). Browser checks use Playwright and Chromium. The commands below use new destinations. The first legacy command reconstructs V8 predictions independently of test scores. The second compares the saved programs and Local's full transcripts with the sealed run. [Native verification](docs/v2-native.md) reuses the two verified build directories.

~~~sh
python -B -m tools.delta_report --run runs/v9 --out build/v9-report
python -B -m tools.delta_behavior --run runs/v9 --out build/v9-behavior.json
python -B -m tools.delta_legacy --cache build/v9-replay.jsonl
python -B -m tools.delta_legacy --cache build/v9-replay.jsonl --out build/v9-replay.csv
python -B -m tools.publish_local_v9 --run runs/v9 --demo build/v9-assets
python -B -m tools.delta_export --run runs/v9 --panel pulse --seed 70001 --budget 1 --peer local --cell curtain --pair 1 --out build/v9-pair
python -B -m tools.native_delta --run runs/v9 --native runs/v2-arm64 --out build/v9-arm64.json
python -B -m tools.native_delta --run runs/v9 --native runs/v2-x64 --out build/v9-x64.json
~~~

## V8 · Protected replay with a public connector diagram

Use CPython 3.12.10 and NumPy 2.4.3 at the project root, preserving LF endings. The original [registration](configs/freeze-v8.json) binds the [source and protocol](PROTOCOL-v8.md) and the original development receipt. Reissuing the run command on the sealed archive checks its integrity and exits. The verify command rebuilds every policy from the archived answers, recompiles every controller, regenerates the cohorts, scores every tick and recomputes intervals and decisions. The [independent audit](docs/v8-audit.md) reconstructs the predictor and orders separately. The [counterfactual enumeration](docs/v8-planning.md) uses only the public configuration.

~~~sh
python -B -m apex run --out runs/v8
python -B -m apex verify --run runs/v8
python -B -m apex verify --run runs/v8-dev
python -B tools/audit_apex.py --run runs/v8
python -B -m tools.apex_bounds
python -B -m unittest discover -s tests
python -B -m tools.check_apex
~~~

Use `python -B -m apex develop --out build/v8-dev` and `python -B -m apex run --out build/v8-repeat` for separate copies. Keep the prior campaign folders. Repeat the command with the same destination to resume a partial run. Repetitions use the same registered cases. A new policy needs a new development and test split.

Open [the dashboard](demo/apex.html) directly or run `python -m http.server 8794 --bind 127.0.0.1 --directory demo` and visit [the local site](http://127.0.0.1:8794/apex.html). [The viewer guide](docs/v8-viewer.md) describes the diagram and the Live lab. Browser checking uses Playwright with Chromium. The commands below reconstruct reports, regenerate the two browser data files, export a single history pair, and check every Targeted and Myopic deployment at one and two replays against the [existing Windows builds](docs/v2-native.md).

~~~sh
python -B -m tools.apex_report --run runs/v8 --out build/v8-report
python -B -m tools.apex_legacy --out build/v8-legacy.csv
python -B -m tools.publish_local_v8 --run runs/v8 --demo build/v8-assets
python -B -m tools.apex_export --run runs/v8 --panel ring --seed 60001 --budget 1 --peer myopic --cell crossing --pair 1 --out build/v8-pair
python -B -m tools.native_apex --run runs/v8 --native runs/v2-arm64 --out build/v8-arm64.json
python -B -m tools.native_apex --run runs/v8 --native runs/v2-x64 --out build/v8-x64.json
~~~

Use an empty pair output folder and a fresh filename for the legacy CSV. The supplementary legacy check fits the unchanged V7 Targeted policy with the new seeds and resolves its controller bytes against the sealed V8 scores. For seeds with a disagreement replace `--cell crossing --pair 1` with `--cell primary --find win` or `--cell primary --find loss`. The export includes the public order, answers with the bracketed device position marked, complete controller bytes and histories.

The [configuration](configs/apex-v8.json) specifies the storage order. Each seed has a checkpoint, costs, compressed labels, drawing, hidden key for auditing, and 264 consecutive 476-byte CPT1 tables ordered by panel, budget and arm. The zero-based entries in `ids.json` index `tables.bin`, `scores.json.gz` and `products.json`. Unpack `cases.gz` as signed int8 with shape (24, 159744, 2, 2). The last axis gives terminal action and first error tick, with −1 for a clean history. The four final families are primary.

## V7 · Scheduled replay with Peak

From the project root use CPython 3.12 and the pinned NumPy version used for V6. Keep LF endings. [The registered schedule](PROTOCOL-v7.md) fixes the seven panels, all training seeds, data generation and assessment. The first command checks the existing seal and exits. Full verification regenerates each decision from recorded terminal replies, verifies canonical model bytes, regenerates the histories, rescores all cases and recomputes the paired intervals. The [independent audit](docs/v7-audit.md) implements the predictor separately and checks each input tick. The [identification solver](docs/v7-planning.md) needs only the configuration.

~~~sh
python -B -m prism run --out runs/v7
python -B tools/audit_prism.py --run runs/v7
python -B -m prism verify --run runs/v7
python -B -m prism verify --run runs/v7-dev
python -B -m tools.prism_bounds
python -B -m unittest discover -s tests
python -B -m tools.check_prism
~~~

The browser check uses Playwright and Chromium. Open [the dashboard](demo/prism.html) directly or serve the demo folder locally as below. The [viewer guide](docs/v7-viewer.md) covers controller filters, leading assignments and archived live replay. To run another copy use `python -B -m prism develop --out build/v7-dev` and `python -B -m prism run --out build/v7-repeat`. Resume with the same directory. Repetitions use the same registered cases. The [existing freeze](configs/freeze-v7.json) binds the original development receipt.

~~~sh
python -B -m tools.prism_report --run runs/v7 --out build/v7-report
python -B -m tools.publish_local_v7 --run runs/v7 --demo build/v7-assets
python -B -m tools.prism_export --panel scan --seed 50001 --budget 1 --peer peak --cell handoff --pair 1 --out build/v7-pair
python -B -m tools.native_prism --run runs/v7 --native runs/v2-arm64 --out build/v7-arm64.json
python -B -m tools.native_prism --run runs/v7 --native runs/v2-x64 --out build/v7-x64.json
~~~

Choose an empty pair output folder. Replace the pair selector with `--cell primary --find win` for a seed with a Targeted-only success or `--find loss` for a peer-only success. The native commands require the [matching Windows builds](docs/v2-native.md). They check every Targeted and Peak slot at both focal budgets under canonical and R1 event order.

The [configuration](configs/prism-v7.json) fixes storage order. Each seed has a checkpoint, costs, a compressed record of common and purchased labels, and 140 consecutive 476-byte CPT1 tables in panel, budget and method order. Use `ids.json` to look up a table by panel, seed, budget and method. Each zero-based ID indexes `tables.bin`, `scores.json.gz` and `products.json`. Unpack `cases.gz` as signed int8 with shape (24, 112640, 2, 2). The last axis stores terminal answer and first error tick, with −1 for a clean history. The final four families are the primary endpoint.

## V6 · Planning with a fixed predictor

Run from the root with CPython 3.12.10 and NumPy 2.4.3. Preserve LF line endings and keep the V2–V5 evidence folders. Open [the dashboard](demo/horizon.html) directly, or use `python -m http.server 8794 --bind 127.0.0.1 --directory demo` and visit [Horizon](http://127.0.0.1:8794/horizon.html). The [viewer guide](docs/v6-viewer.md) covers the five panels, surviving programs, question logs and Live lab handoff.

~~~sh
python -m horizon run --out runs/v6
python -B tools/audit_horizon.py --run runs/v6
python -m horizon verify --run runs/v6
python -m horizon verify --run runs/v6-dev
python -m unittest discover -s tests
python -B tools/check_horizon.py
~~~

The first command checks an existing seal and exits. The [independent audit](docs/v6-audit.md) recreates the predictor, checks Entropy's weighted choices, recovers the compiled controllers and rechecks decisions from saved outcomes and interval endpoints. Full verification repeats question selection from recorded answers, reconstructs every held-out history, scores each table and recomputes all intervals. The browser check needs Python Playwright and Chromium. The [source freeze](configs/freeze-v6.json) already binds the development receipt. For separate copies, use `python -m horizon develop --out build/v6-dev` and `python -m horizon run --out build/v6-repeat`. Reissue an interrupted command with the same destination to resume completed training checkpoints. Repetition reuses the registered seeds and test cases.

### Rebuild reports and inspect one example

~~~sh
python -m tools.publish_local_v6 --run runs/v6 --demo build/v6-assets
python -m tools.horizon_report --run runs/v6 --out build/v6-report
python -m tools.horizon_export --run runs/v6 --panel shuffled --seed 40001 --budget 1 --peer entropy --cell mirror --pair 1 --out build/v6-sample
~~~

Choose a fresh export directory. Load its `pair.json` through **Open pair JSON** in [the matching lab](demo/live.html#v6=40001,1,entropy,shuffled). Replace `--cell mirror --pair 1` with `--cell primary --find win` or `--cell primary --find loss` to select a specific outcome if available. Pair numbers are one-based in the interface. The exported CSV brackets the event whose meaning is measured. For device questions, replay the setup prefix and suffix with their canonical meanings and apply the seed's binding to the single device event. The bindings are evaluator metadata. The learner only sees terminal answers.

The [24-assignment walkthrough](demo/decisions.html) is a separate simulation based on the first Cold seed. The [ceiling analysis](docs/v6-ceiling.md) checks exact identification using an independent enumeration, without reading the test results. Compare the JSON output with [the saved analysis](docs/v6/ceiling.json).

~~~sh
python -m tools.horizon_decisions --run runs/v6 --seed 40001 --demo build/v6-assets
python -m tools.horizon_ceiling
python -B tools/check_decisions.py
~~~

### Archive layout

The [configuration](configs/horizon-v6.json) lists panels and methods in storage order. Each seed folder contains the checkpoint, costs, answer log and `models.bin` with 100 consecutive 476-byte CPT1 tables in panel, budget, method order. Each method stores the number of surviving programs before replay and after each of 16 answers. To score a device, the evaluator rewrites only the order of event columns into the canonical alphabet. The [tests](tests/test_horizon_replay.py) check this identity under every permutation, V5 historical parity, prefix consistency, greedy rollouts over all 24 most probable initial assignments and identical bootstrap results for compressed and dense layouts.

Use `ids.json` indexed by panel, seed, budget and method to look up the zero-based table ID. The ID indexes `tables.bin`, `scores.json.gz` and `products.json`. Decompress `cases.gz` as signed int8 with shape (number of distinct tables, 73728, 2, 2). The last dimension stores terminal output and zero-based first error, with −1 for a clean history. The same test pairs recur across panels. Only the last four families enter the primary clean-pair score. The [permutation breakdown](docs/v6/bindings.csv) is descriptive and leaves the registered decisions unchanged.

### Check the C99 interpreters

~~~sh
python -m tools.native_horizon --run runs/v6 --native runs/v2-arm64 --out build/v6-arm64.json
python -m tools.native_horizon --run runs/v6 --native runs/v2-x64 --out build/v6-x64.json
~~~

These commands use the [Windows builds](docs/v2-native.md) on a compatible host. They select all 20,480 Targeted and Entropy slots at one and two replays. Each distinct table runs on both canonical and R1 inputs. The [checker](tools/native_horizon.py) compares transitions and actions, final answers, first errors and reset boundaries. This checks archived canonical controllers separately from learning and from the all-history equivalence test.

The [ARM64](runs/v6-arm64.json) and [x64](runs/v6-x64.json) reports came from the same Windows ARM64 host, with x64 running under emulation. Both checked all 24 distinct focal tables. Each execution included 147,456 reset boundaries in addition to 14,237,030 history events. Each build agreed with the recorded traces and cases over 690,455,328 ticks. The two reports differ only in the binary, build receipt and target fields.

## V5 · Whole-program fitting and two adaptive questions

Open [the explorer](demo/pinpoint.html) directly or start `python -m http.server 8794 --bind 127.0.0.1 --directory demo` and visit [the local page](http://127.0.0.1:8794/pinpoint.html). See the [viewer guide](docs/v5-viewer.md) for the live comparison and exports. From the repository root, use CPython 3.12.10, NumPy 2.4.3 and LF files as in V4. Preserve the V2–V4 archives. The offline browser check uses Python Playwright and Chromium.

~~~sh
python -m pinpoint run --out runs/v5
python tools/audit_pinpoint.py --run runs/v5
python -m pinpoint verify --run runs/v5
python -m pinpoint verify --run runs/v5-dev
python -m unittest discover -s tests
python tools/check_pinpoint.py
~~~

The first command checks an existing seal and exits. The [independent audit](docs/v5-audit.md) checks the evidence and decisions with the stored interval endpoints. Full verification reconstructs the training paths from recorded answers, regenerates the histories and case records and recomputes the intervals. To repeat training in fresh directories, use `python -m pinpoint develop --out build/v5-dev` and `python -m pinpoint run --out build/v5-repeat`. Repeat a command to resume interrupted work. The [source freeze](configs/freeze-v5.json) already binds the development receipt. Repeating this design reuses the same examples.

### Extract results and individual trials

~~~sh
python -m tools.publish_local_v5 --run runs/v5 --demo build/v5-assets
python -m tools.pinpoint_report --run runs/v5 --out build/v5-report
python -m tools.pinpoint_export --seed 30002 --panel lean --budget 1 --peer matched --cell primary --find loss --out build/v5-example
~~~

The first two commands regenerate the demo data and report tables. The third exports the paired histories, both CPT1 controllers and the full paid question log. Use an empty destination. In [Live lab](demo/live.html#v5=30002,1,matched,lean), choose **Open pair JSON** and select the exported `pair.json`. Try `--find win` for the other outcome, or replace `--cell primary --find loss` with `--cell braid --pair 20` for a one-based family index. Three [example bundles](examples/v5) are included.

Every seed directory stores the checkpoint, costs, answers and 64 consecutive 476-byte tables in `models.bin`. Standard precedes lean. Within each panel the order is budget first, then method, following the [configuration](configs/pinpoint-v5.json). The shared `ids.json` maps panel, seed, budget and arm to a zero-based index in `tables.bin`, `scores.json.gz` and `products.json`. The decompressed `cases.gz` holds signed int8 values with shape 1,809 × 43,008 × 2 × 2 in table, pair, member, field order. Fields are final action and zero-based first error (−1 if clean). The two panels share the same histories. Do not count them as independent test sets.

### Native replay

~~~sh
python -m tools.native_pinpoint --run runs/v5 --native runs/v2-arm64 --out build/v5-arm64.json
python -m tools.native_pinpoint --run runs/v5 --native runs/v2-x64 --out build/v5-x64.json
~~~

The [C99 builds](docs/v2-native.md) ran on the same Windows ARM64 host with x64 under emulation. All 4,096 Targeted and Matched selections at one and two replays reduce to 84 distinct tables. Each table ran on both wire representations across 86,016 histories. Each build checked 1,295,528,976 ticks including boundary resets. Both [ARM64](runs/v5-arm64.json) and [x64](runs/v5-x64.json) matched the archived actions, transitions, final outputs and first errors. The only differing receipt fields are the binary, build receipt and target. The all-history equivalence test is separate from this native replay.

## V4 · Replay with one to 32 units

Open [the results explorer](demo/focus.html) directly or use the [local page](http://127.0.0.1:8794/focus.html) with the server command below. Use the same CPython 3.12.10 and NumPy 2.4.3 setup as V3. Keep the project directory intact, including V2 and V3 splits, and preserve LF line endings. Run from the project root.

~~~sh
python -m focus run --out runs/v4
python tools/audit_focus.py --run runs/v4
python -m focus verify --run runs/v4
python -m focus verify --run runs/v4-dev
python -m unittest discover -s tests
python tools/check_focus.py
~~~

On an existing sealed directory, `run` validates the receipt and stops. The independent audit checks paid answers, program evidence, all-history equivalence, control selection, primary count differences and decisions using the stored intervals. The longer `verify` replays all questions using recorded answers, checks controller bytes, regenerates the histories and all case records, and recomputes all 32 sets of bootstrap intervals. See the [C99 instructions](docs/v4-native.md) for the two native executions.

### View or rebuild the evidence

~~~sh
python -m tools.publish_local_v4 --run runs/v4 --demo build/v4-assets
python -m tools.focus_report --run runs/v4 --out build/v4-report
python -m tools.focus_export --seed 20001 --budget 4 --peer weighted --cell relay --pair 1 --out build/v4-example
~~~

The export contains the exact two learned tables, their paid questions and one pair. Open the [V4 lab](demo/live.html#v4=20001,4,weighted) and choose **Open pair JSON**. Replace `--pair 1` by `--find win` or `--find loss` to select the first pair with that outcome in a particular family. An empty selection is reported. Each export needs its own empty destination.

Each seed directory contains a training checkpoint, ordered answers, costs, CPT1 programs and first errors. Programs in `models.bin` have 476 bytes each in budget-major, method-minor order using the [registered arrays](configs/focus-v4.json). The decompressed `cases.gz` is signed int8 in the same order with dimensions 8 × 9 × 30,720 × 2 × 2. The final axis stores final answer and zero-based first error (−1 means clean). Development has 256 pairs in place of 30,720. The full-sequence counts and all denominators live in `scores.json.gz`. The JSON product certificates include a shortest distinguishing word for every non-equivalent model.

To reproduce into separate folders, use `python -m focus develop --out build/v4-dev` and `python -m focus run --out build/v4-repeat`. Repeat the same command to resume after interruption. The committed [source freeze](configs/freeze-v4.json) already binds the development receipt. Repetition uses the same seed panel and test cases and supplies no new empirical evidence.

## V3 · Consistency across 100 training seeds

Unpack the archive into a new directory and enter **SONAPSE-SUPERMIX-COUNTERPOINT**. Keep the LF line endings and the included V2 archives. V3 verifies that its paired histories do not overlap those older cases. Open the [V3 results](demo/frontier.html) or [live models](demo/live.html#v3=10001,16,predictive) from disk. The pages need only the adjacent demo assets. For localhost use the server command in the V2 section and visit [Replay consistency](http://127.0.0.1:8794/frontier.html).

The experiment and audit use CPython 3.12.10 and NumPy 2.4.3 locally. Full regression tests also use the V1 CPU environment described below. The browser test requires Playwright and Chromium. These checks read the supplied artifacts.

~~~sh
python tools/audit_frontier.py --run runs/v3
python -m frontier verify --run runs/v3
python -m frontier verify --run runs/v3-dev
python -m unittest discover -s tests
python tools/check_frontier.py
~~~

The audit checks 515 files and 4,400 programs, then replays 400 seed/method combinations at budget 16. It uses saved interval endpoints. The full verifier reconstructs model bytes using only recorded replies, checks all raw cases, and recomputes all six contrasts and their bootstrap intervals. The recorded campaign took 101.74 seconds. Reproduction speed varies. Use [native replay instructions](docs/v3-native.md) for C99.

To repeat the same development or locked calculation locally, supply fresh output folders. The official registration is already frozen. Never change the registration for a reproduction. Repeating the same command after interruption resumes from the completed seed checkpoints. Repeating on a sealed run only verifies its hashes. Only a fresh study and untouched cases could contribute new evidence.

~~~sh
python -m frontier develop --out build/v3-development
python -m frontier run --out build/v3-reproduction
python -m frontier verify --run build/v3-reproduction
python -m tools.publish_local_v3 --run runs/v3 --demo build/v3-assets
~~~

### Export a pair, its questions and the actual programs

~~~sh
python -m tools.frontier_export --seed 10082 --budget 16 --peer weighted --cell cascade --pair 1 --out build/v3-example
~~~

Select a seed from 10001–10100, a registered budget, any comparison method and a one-based pair number within the chosen cell. Use an empty output folder. Load `pair.json` via **Open pair JSON** in the V3 live lab. Inspect the two CPT1 files with the supplied C99 interpreter. The `questions.csv` file lists every charged terminal query on each arm, including the repeated common screen. The [two example folders](examples/v3/) are ready to use.

### Archive layout

The registered configuration in `runs/v3/start.json` gives the order of budgets and arms. Each seed's `models.bin` is the concatenation of 476-byte programs in budget-major, then arm-major order. The corresponding `labels.json.gz` and `costs.json` are bound by the training checkpoint. The later `cases.gz` file holds a C-order signed byte array shaped (4, 11, 12288, 2, 2) in a locked run. The last axes index the two histories and their terminal output and zero-based first error. A first error of −1 means the whole history passed. The final campaign receipt covers all training and test files. The lab validates V3 replay version, receipt and program bytes on import.

## V2 · Pending edits

Unpack the archive and enter **SONAPSE-SUPERMIX-COUNTERPOINT**. Keep LF line endings. The browser pages are ready to use without installing dependencies. Open [the live lab](demo/live.html) or [the results explorer](demo/challenge.html) directly in a browser. To serve just these pages locally, use `python -m http.server 8794 --bind 127.0.0.1 --directory demo` and visit [the lab](http://127.0.0.1:8794/live.html).

The following checks use Python 3.11 or later and only the standard library. They leave the archived run untouched.

~~~sh
python -I -S tools/verify_v2.py runs/v2/certificate.json
python -I -S tools/audit_v2.py --run runs/v2
python -I -S tools/trace_dominance.py --run runs/v2 --out build/dominance.json
~~~

Expect 18 required states. The audit checks 365 sealed files and scores 320 programs on 1,920 paired layouts. It verifies input and training-label records and reproduces the observed comparisons. The third command searches for [shortest counterexamples](docs/v2-dominance.md) in 280 comparisons. It is separate from the registered evaluation.

For full numerical replay, including the bootstrap intervals and controller reconstruction, the recorded v2 environment used CPython 3.12.10 and NumPy 2.4.3. The v1 CPU environment below also works. The first two commands verify the stored campaigns. The last two write disposable copies of the reports and data bundles into build.

~~~sh
python -m challenge verify --run runs/v2
python -m challenge verify --run runs/v2-dev
python -m tools.v2_diagnostics --run runs/v2 --out build/v2-report
python -m tools.publish_local_v2 --run runs/v2 --demo build/v2-assets
~~~

For a fresh local reproduction use separate output folders. These commands repeat the existing experiment with the same seed panel and layouts. They add no new independent evidence. A repeated invocation resumes at a checkpoint or verifies an existing seal and exits. The archived run took 24.52 seconds. The local freeze is recorded in [the ledger](LEDGER.md).

~~~sh
python -m challenge develop --out build/v2-development
python -m challenge run --out build/v2-reproduction
python -m challenge verify --run build/v2-reproduction
~~~

The [C99 instructions](docs/v2-native.md) cover canonical and R1 replay. V2 interprets codes 4 through 8 differently from v1. Use the matching task, reference and table. For the three optional browser integration checks, install Playwright with Chromium or use an existing installation. They operate on local files, including the linked case and JSON round trips.

~~~sh
python tools/check_challenge.py
python tools/check_live.py
python tools/check_demo.py
~~~

## V1 · From an empty folder

Unpack the supplied local zip into an empty directory, then enter **SONAPSE-SUPERMIX-COUNTERPOINT**. Keep the file layout and LF line endings intact. The following checks need only Python 3.11 or later, with no installation, model, account or network. They read the archived trials.

~~~sh
python -I -S tools/verify_witness.py data/witness.json
python -I -S tools/audit_cases.py --run runs/v1
python tools/summarize.py --run runs/v1 --out build/report
~~~

Expect minima 2, 3, 9 and a deliberately wrong LEFT at the second tick. The case audit checks 162 digests, 100 serialized tables, the validation decision, pair and abstention counts and zero gain on five seeds. It independently reads historical writes going backward from each query. It cannot re-execute the GRU or bootstrap. For a quick visual check double-click [the offline demo](demo/index.html).

## Full CPU environment

The recorded environment was CPython 3.12.10 AMD64 on Windows ARM, NumPy 2.4.3 and PyTorch 2.11.0+cpu. A matching Python and packages already on PATH suffice. On another Windows PC with dependencies pre-staged in a wheelhouse, the following PowerShell setup uses only local files. Supply all transitive CPU wheels for the selected Python platform. The source bundle does not include wheels.

~~~powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install --no-index --find-links ..\wheelhouse -r requirements.txt
$env:Path = "$PWD\.venv\Scripts;$env:Path"
~~~

Use the same environment for byte replay of float model decisions. Other versions and CPU libraries can round differently. The exact checker has no NumPy dependency. The optional native unittest needs a discoverable C99 compiler and otherwise reports a skip. The test command below does not train on or evaluate fresh locked examples.

~~~sh
python -m unittest discover -s tests
python -m counterpoint smoke
python -m counterpoint verify --run build/smoke
python -m counterpoint run --config configs/protocol-v1.json --development --out build/dev
python -m counterpoint verify --run runs/v1
~~~

The last command checks the freeze, hashes, regenerated cohort equality, saved table witnesses, all saved model predictions including float and quantized storage, decoder aliases, selection and paired resampling. It does not refit any model. The program records results in the chosen run directory. Do not add analysis files there.

## Repeat the registered experiment

The v1 study is complete. To verify it, prefer the read-only commands above. If an independent computational reproduction is needed, use a new folder. This spends CPU time on the same design and cannot create new evidence.

~~~sh
python -m counterpoint run --config configs/protocol-v1.json --out build/reproduction
python -m counterpoint verify --run build/reproduction
python -I -S tools/audit_cases.py --run build/reproduction
~~~

The CLI enforces the saved source hash list before locked mode. The only mode changes are the smoke and development reductions, plus the output location. Do not regenerate the registration to bypass a mismatch. Compare model and per-cell results, not timestamps or total wall time. The original run took 98.5 seconds here. There is a 30-minute checkpoint boundary between seeds. Repeating the identical command resumes from saved seed checksums and cached split files. A sealed directory returns immediately after checking its manifest. A corrupt or changed file is a reason to inspect the copy and restore it from the archive, never to retune against a revealed outcome. See [LEDGER.md](LEDGER.md).

## Native build and restart

The supplied executables target Windows. To rebuild locally use a supported compiler as described in [runtime.md](docs/runtime.md). Choose a dedicated build directory. This also measures timing, checks malformed inputs and compares fresh-process restart.

~~~sh
python -m tools.parity --table runs/v1/11/targeted.cpt --out build/native
python -m tools.native_cases --run runs/v1 --native build/native --out build/native/archived.json
~~~

For the two local builds, pass **--cc zig-arm64** or **--cc gcc** to the parity command in distinct output directories. The former uses the installed ziglang 0.17.1 Python package. The native case command executes only the locally selected interpreter on the saved episodes. The stream prepends a reset to each history. It checks both raw channels and canonical observations.

## Optional demo rebuild

The browser pages are prebuilt. These commands recreate them from the saved artifacts. Only the final UI test needs Playwright (tested with 1.65.2) and an installed Chromium. It opens offline file URLs.

~~~sh
python tools/make_demo.py --table runs/v1/11/targeted.cpt
python tools/make_results.py --run runs/v1
python tools/check_demo.py
~~~

The calibration page processes the embedded CPT1 bytes. Recorded failures on the results page are playback. No hosted service, LLM, WASM or web build step is used.
