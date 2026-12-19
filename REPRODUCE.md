# Reproduction and resumption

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
