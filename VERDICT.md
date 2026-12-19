# Verdict • COUNTERPOINT v1

The [v2 pending-edit study](VERDICT-v2.md) follows up on this tie with a separate task, registration and evaluation.

**Fail for the proposed advantage.** Targeted replay tied the predictive baseline at 100% on every training seed. Both methods produced the same 242 bytes. The deterministic two-slot rule, full-screen extraction and bounded synthesis also scored 100%.

| Claim | Verdict | What the evidence says |
|---|---|---|
| Targeted replay improves the strongest matched learner by ≥10 points | **Fail** | Predictive completion left no errors to improve on. The paired gain was 0.0 percentage points with a 95% interval of [0.0, 0.0]. |
| Exact memory is necessary under the canonical contract | **Pass** | Two, three and nine states are necessary and sufficient for the fork, one-slot and full tasks respectively. Each pair of full states has a distinct legal one-step witness. |
| Oracle-labelled extraction can compile a correct tiny program | **Pass** | For all five seeds, every reachable pair in the product of the targeted program and independent task specification matched. |
| Frozen GRU answers reliably yield an exact targeted controller | **Fail** | Only seed 71 produced an exact table. Mean both-correct success across the two shifts was 58.54%. |
| A frozen table works across both known sensor mappings | **Pass** | Two 52-byte adapters recovered every event, and the C programs produced identical traces. |
| Blindly reuse the old sensor codebook | **Fail** | The old mapping recovered 0 of 99,840 events on the new vocabulary. The targeted table still got 115 of 576 answerable pairs right. |
| A controller can discover its own memory representation without supplied probes | **Inconclusive** | We supplied the access histories and two single-slot questions that already separate all nine states. |
| Native size, parity and fresh-process restart on this PC | **Pass** | The ARM64 build used an estimated 536 incremental bytes and the x64 build 584. Both resumed at the saved position with identical subsequent outputs. |

## The registered comparison

The [validation decision](runs/v1/selection.json) preceded [acquisition](runs/v1/acquisition.json). Predictive completion averaged 100% validation pair success, uniform replay 39.86% and plain extraction 36.81%. All three fit the 512-byte cap. No seed failed and no test outcome was used to change a scored method.

Each number below counts correctly answered **pairs out of 576**. The same 288 interleaving layouts and 288 reset layouts were reused across methods, renderings and seeds. Each pair required two correct answers. A further 288 familiar pairs and 288 single unknown probes were scored separately.

| Training seed | Targeted | Predictive | Uniform | Plain | Float GRU | Targeted from GRU |
|---:|---:|---:|---:|---:|---:|---:|
| 11 | 576 | 576 | 153 | 153 | 221 | 240 |
| 29 | 576 | 576 | 188 | 258 | 141 | 290 |
| 47 | 576 | 576 | 223 | 188 | 201 | 290 |
| 71 | 576 | 576 | 223 | 191 | 332 | 576 |
| 101 | 576 | 576 | 177 | 153 | 275 | 290 |

The targeted and predictive tables each scored 288/288 on familiar pairs and on each shift. Both cleared 90% absolute and zero familiar loss. They missed the ten-point advantage and strictly positive lower bound. All five seed differences and all leave-one-out means were zero. The [10,000 paired bootstrap resamples](runs/v1/contrast.json) average seeds within each group and resample groups within composition. The degenerate interval describes this paired comparison only. It gives no precision guarantee on another grammar.

## What failed and why

* **The task supplied strong clues.** The 189 charged terminal labels cover every elementary transition signature. Targeting the remaining 12–15 disagreements was enough with 20 refits. Predictive completion inferred missing updates by learning whether each answer stays fixed or takes a constant value. Exhaustive use of those labels and [exact search](docs/synthesis.md) converged to the same bytes. The narrow contrast measured replay selection under this strong prior.
* **A smaller table hid errors.** At 164 B the targeted program still solved 576/576 answerable pairs but returned UNKNOWN correctly on only 139/288 separate unknown probes. Its shortest counterexample is `SET_A0, QUERY_B`. It answers LEFT without any B write. In the interleaved cell only 118 of 576 complete histories were error-free, despite perfect final pair success. At 112 B only 290/576 answerable pairs survived. All three models fit all three registered size caps.
* **A teacher's mistake can survive extraction.** The seed 11 GRU-labelled table emits LEFT on `SET_A0, SET_B1, QUERY_XOR`, which should yield RIGHT. Over all seeds the targeted GRU extraction agreed with the GRU on 66.77% of individual held-out terminal decisions. Relative to the task it scored 58.54% of pairs, versus 40.625% for the direct float GRU and 60.97% for predictive extraction from the same teacher. Fidelity and correctness measure different things.
* **Recent inputs do not identify the answer.** The reactive, four-token window, four-gram and shuffled-label controls solved zero pairs. Each twin shares its suffix and requires the opposite answer. The explicit two-register rule solved every trace. See [all methods](docs/scores.md) and [raw counts](docs/cells.csv).

## Decision and next experiment

Keep this version as an engineering benchmark and a negative result. Do not promote the replay method. For a fresh preregistration, withhold some access words, charge each queried label as it is requested, and include tasks whose states require multi-step distinguishing probes. Benchmark adaptive probing against predictive completion and exact synthesis on new layouts. Include correct abstention and complete-trace correctness in the primary score. The v1 data are now public to the local workspace and cannot serve as a fresh test.
