# V10 · Choosing questions by rehearsing the consequences

Suppose the next two questions can identify exactly the same number of devices in two different ways. In the remaining cases, the predictor might still deploy the wrong controller. Those two wrong controllers can make very different mistakes. This is where the choice of question can matter even when one-replay exact recovery has reached its [ceiling](v9-planning.md).

## What each policy knows

The trusted setup and predictor are identical across policies. At a drawn connector, four possible assignments out of the 24 leading programs fit the public order. All 840 hypotheses remain in the predictor before the first measurement, including off-diagram competitors. The diagram influences what to ask. It has no role in choosing the first maximum-weight surviving program for deployment. Every policy buys exactly two terminal answers per replay and uses its own transcript. The 476-byte result runs without the planner.

Local solves the current two-answer problem, including the best follow-up for every possible first answer. A leaf contributes one exact solution if its first surviving leader is a supported truth in that leaf. Otherwise it contributes zero. Local therefore maximizes one-replay exact recovery over the four uniformly likely assignments. V9 Targeted, retained here as Guarded, uses ARM and SWAP placement to rank partial repairs. An incorrect ARM port can be a serious problem, but the consequences also depend on the other ports and the workload.

## Hypothetical rehearsal

The [practice generator](../balance/practice.py) produces 16,384 input pairs without consulting a device or the test set. The reference for each comparison is a possible program reconstructed from the common setup. It could be wrong. A practice pair scores one if both trajectories match that program at every tick, zero otherwise. Four banks stress bit value, guards, overwrites and missing locations. The public [input archive](../data/v10-practice.bin.gz) contains length-prefixed event bytes and no answer labels. Leading resets, shorter edit paths and separate random streams distinguish the practice inputs from the [locked jobs](v10-cohort.md).

Every possible true wiring can be relabeled to the canonical order. If the proposed deployment is D and the hypothetical truth T, the command at canonical slot c is D at the physical position where T places c. The 24 canonical profiles therefore cover the 576 ordered comparisons of leading programs. The [independent audit](../tools/audit_balance.py) checks this reduction by compiling all 576 combinations into canonical bytes and looking up their complete agreement counts.

## Search and safeguards

The [planner](../balance/replay.py) simulates Local under each hypothetical truth. It does not read a Local run. At the first purchase it considers an adaptive four-answer tree. Branches adapt to answers, while each hypothetical truth determines a deployment at the end of each replay.

* Preserve each Local exact recovery at both checkpoints. This forces identical exact status at one replay on supported devices. A gain on a still-incorrect deployment can be real without changing exact status.
* At the first checkpoint require nonnegative total practice gain and at least two improving hypothetical devices per declining one. Sum the changes in each practice bank across the four devices. Maximize the average of those four sums plus the weakest sum. Integer arithmetic removes rounding ambiguity.
* At the second checkpoint allow a different deployment only if it improves by more than 256 of 16,384 practice pairs for that particular truth. Then apply the [registered tie order](../PROTOCOL-v10.md). Local itself is feasible, with zero change.
* Keep the entire selected map feasible at every step on all supported branches. Among eligible questions use Peak and then the public seeded menu order. After four purchases use the existing Peak continuation and singleton fallback. When a false drawing loses all support, the guarantee ends. Without any drawing the three planners use Myopic.

Tests inducing the same partition on a branch share the same attainable deployments there. The search merges those partitions, then restores the full tests for tie breaking. A repeated coordinate would be constant after its own answer. The menus have enough fresh constant tests for substitution. The independent checker follows the actual coordinates with the previously used questions excluded. A first-replay-only call still selects a plan using the publicly known second measurement window. It buys no second-replay answers.

The score trades aggregate and weakest-workload gains. It can sacrifice an individual partial deployment or an opportunity to recover another exact program later. An accurate practice forecast is an empirical question. Neither predictor confidence nor the practice objective enters the clean-pair test.

## How much exact recovery is possible?

The [independent enumerator](../tools/balance_bounds.py) checks every one of 24 physical orders with four possible mounts per order. A program that is already the first surviving leader can always be deployed again on the branch where it is true. The exact-count bound follows by splitting on each legal question and adding the best counts over disjoint answer branches. See the [V9 argument](v9-planning.md) and [all attainable joint counts](v10/bounds.json).

The table counts exact recoveries out of **96 possibilities per schedule**. The illustration uses sorted question coordinates for tie breaking. The benchmark uses a seeded order. The exact count ceilings apply in either order. The policy examples below apply to the sorted illustration only.

| Schedule | First maximum and all three policies | Local at two | Guarded at two | Targeted at two | Second maximum retaining the best first count |
|---|---:|---:|---:|---:|---:|
| Pulse | 36 | 60 | 72 | 68 | 72 |
| Blackout | 48 | 52 | 60 | 60 | 72 |
| Duplex | 44 | 76 | 84 | 80 | 88 |
| Rotary | 36 | 76 | 80 | 84 | 84 |
| Ring | 48 | 92 | 92 | 92 | 96 |
| Tile | 48 | 96 | 96 | 96 | 96 |
| Paired | 48 | 92 | 96 | 96 | 96 |

The last column constrains only a count. It permits changing which devices are correct. Targeted must preserve each correct Local device at both checkpoints. In this illustration it also recovers fewer exact assignments than Guarded at two on Pulse and Duplex. This can be a cost of prioritizing broader gains at one. It is useful to inspect the second budget separately.

## Try it

Use the trusted flag only if the device satisfies the [connector contract](../PROTOCOL-v9.md). The simulated fixture below uses development seed 11004. Replace the callbacks with providers that obey the same setup and sensor conventions. Passing just one arm buys only that arm's answers.

~~~python
from challenge.learn import probe_word
from delta.campaign import answer, bindings
from targeted_replay import fit

seed, panel = 11004, "pulse"
key = bindings(seed, panel)

def device(coord):
    state, port, probe = coord
    return answer(probe_word((state, key[port]), probe))

models, log = fit(answer, device, seed, [1, 2], panel, ["targeted"],
                  trusted_layout=True, balanced=True)
assert len(log["common"]) == 72
assert len(log["arms"]["targeted"]["labels"]) == 4
~~~

Use `python -B -m tools.explain_balance --panel pulse --seed 11004` to see all four possible devices, the deployment map and each workload's signed change in agreeing practice pairs. The command uses public inputs only. Changing the seed also changes the public order and question order.

Existing calls retain their behavior. The default remains V7, diagram trust alone selects V8 and `guarded_edits=True` with trust selects V9. The separate [exact-only option](v9-exact.md) remains available when changing partial behavior is unacceptable. The experimental V10 selector requires `balanced=True` with trust, and cannot be combined with `guarded_edits`. The benchmark separately tests incorrect diagrams in Stress.

## Planning cost

The [timing program](../tools/balance_cost.py) uses the sealed development answers in one fresh process per policy, in order Local, Guarded, Targeted. Each fit must ask for the recorded setup and each recorded device coordinate, reach the same survivor counts and produce the exact CPT1 bytes after conversion to scoring coordinates. It matched all 3,063 runs. The clock covers fitting from the in-memory transcript, including the question callbacks and compilation. It excludes interpreter startup, imports, reading the fixtures, hardware latency, canonical translation and comparison.

On a Windows 11 ARM64 laptop with an eight-core Snapdragon X Plus, x64 CPython 3.12.10 under emulation and NumPy 2.4.3, the first one-replay Pulse fit for seed 11001 took 109 ms for Local, 113 ms for Guarded and **4,338 ms for Targeted**. V10 builds its practice profiles on the first use of that setup. Reusing those profiles in the same process amortizes the work. A single first call per process is only an illustration.

These are warm wall-clock times in milliseconds, median / 95th percentile. Each cell includes 255 standalone calls on development seeds 11002–11256. The order of the four requests rotates with each new seed. Each starts again with the 72 setup answers. A two-replay fit asks all four device questions.

| Schedule | Replays | Local | Guarded | Targeted |
|---|---:|---:|---:|---:|
| Pulse | 1 | 1.139 / 3.193 | 1.942 / 6.190 | 1.909 / 5.888 |
| Pulse | 2 | 1.429 / 3.736 | 2.002 / 5.919 | 1.931 / 4.882 |
| Blackout | 1 | 1.437 / 3.012 | 2.950 / 8.534 | 2.796 / 9.450 |
| Blackout | 2 | 1.908 / 3.809 | 3.095 / 6.846 | 2.926 / 5.356 |

[Raw timings](v10/cost.json) include each method's deployment sequence digest and whole-process peak working set. Peaks were 68.3, 74.1 and 79.3 MiB respectively, including the interpreter, imports, cached objects and the development fixture. Windows process CPU counters are coarse for short calls. Elapsed times depend on system load. The deployed CPT1 table is 476 bytes in every case. Only the host preparing it needs the search and practice data.

## Preparing before a device is connected

The [optional reader](../READ-PLANS.md) moves the search ahead of the measurement window. It was built after the registered run. It applies the same policy to the same information and has no role in scoring. This trades additional work and storage at preparation time for quick access to the next question when a device is connected.

The [preparation code](../prepared_replay.py) buys the 72 trusted setup answers once. It rebuilds the common predictor, identifies all four possible wirings from the public order and runs the unmodified selector under each of the four hypotheses. Each hypothetical answer comes from that candidate's votes. Paths with the same answer prefix must have the same next question, survivor count and any available deployment. The compiler rejects conflicting prefixes. A later lookup requires only the actual answers so far and the prepared bytes. At exactly two or four answers it also returns a CPT1 table in physical port order.

The [development check](../tools/check_prepared.py) compared the 1,792 plans for seven trusted schedules and 256 public menus with the development archive. It checked every recorded question, every candidate count and every deployment at one and two replays. For each plan it then tested **all four** mounts by supplying real responses from the simulated device to a normal V10 fit. All 25,512 nodes across the plans were exercised. All 14,336 device-order tables agreed byte for byte, and the 3,584 tables for the recorded assignments also matched after conversion to scoring coordinates.

In this [separate timing run](v10/prepared.json) the first preparation took 4.88 seconds. Subsequent plans took a median 13.95 ms with the practice scores cached. Each plan occupied 3,016–5,068 bytes as JSON, median 3,793. Loading and checking one plan already in memory took a median 2.50 ms. All five lookups along a recorded path together took a median 26.9 microseconds, including the final stop. These timings exclude disk I/O, device response time and interpreter startup. The plan stays on the acquisition host. Only the chosen 476-byte table is needed by the deployed runtime.
