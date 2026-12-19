# What can a better replay question change?

[Local](../apex/replay.py) looks one replay ahead. It chooses two measurements to maximize the number of possible devices for which the deployed controller will be exactly right. It already considers how the second measurement could depend on the first answer. It also accounts for competitors that the public drawing rules out but that the predictor could still deploy.

## The first-replay limit

The trusted setup leaves 840 hypotheses, including 24 highest-weight programs. Each leader assigns ARM, CANCEL, SWAP and IDLE to four ports. Four of those assignments are consistent with a valid public drawing. The predictor is fixed, including all off-drawing competitors. After each paid answer it retains all consistent hypotheses. At deployment it chooses the first maximum-weight survivor. The same rule applies to Targeted, Local and every other control.

Consider one branch of an adaptive question tree. Every device in that branch produces the same observations. At most one can equal the deployed leader. The branch contributes one exact recovery if the first remaining leader is one of its supported devices, zero otherwise. Sum these counts across branches, maximizing the continuation after each possible answer. This is Local's objective. Dividing by four gives the expected exact rate under a uniform mount. A policy that keeps **every** Local success cannot add even one more at this checkpoint.

At two replays Local can sacrifice a useful future measurement while breaking a tie at one. Planning through the fourth answer can help. The [enumerator](../tools/delta_bounds.py) constructs the set of all achievable joint counts using partitions of the surviving leaders. A test already used is constant on its branch. Each menu supplies at least four constant tests, so the computation can always substitute a fresh coordinate. The enumerator checks this condition and the first-replay optimum independently of the campaign transcripts.

| Schedule | Eligible coordinates by slot before removing purchases | Exact at 1 | Exact at 2 preserving the best **count** at 1 | Best at 2 alone |
|---|---|---:|---:|---:|
| Pulse | 462 / 81 / 462 / 81 | 36 | 72 | 72 |
| Blackout | 462 / 462 / 308 / 308 | 48 | 72 | 72 |
| Duplex | 462 / 81 / 462 / 81 | 44 | 88 | 96 |
| Rotary | 462 / 81 / 462 / 81 | 36 | 84 | 84 |
| Ring, Tile or Paired, each | 462 throughout | 48 | 96 | 96 |

Each row totals **96 opportunities**, four possible devices for each of 24 orders. [All joint counts](v9/bounds.json) include the policy outcomes for sorted menus as checks. These are theoretical counts. The registered experiment has a seeded tie order, one sampled mount per seed and stricter constraints on which programs can change. The count limit at two is an upper bound for these policies. Duplex shows why sacrificing a correct first deployment can make a later one easier.

## What Targeted optimizes

The [new selector](../delta/replay.py) simulates Local's purchases on every device compatible with the public order. These responses come from the hypotheses. No response from a separate buyer or test history is available to the selector. For each possible device and checkpoint it records the controller that Local would deploy.

At answers two and four the new search must keep that controller or improve the following rank for that specific device.

| Rank | Correct assignments |
|---:|---|
| 3 | Every command |
| 2 | ARM and SWAP, with at least one other error |
| 1 | ARM but not SWAP |
| 0 | ARM is wrong |

An edit first requires activation. Correct activation can make a flip usable even when SWAP is wrong. Correct SWAP can then help in longer sequences. The proxy can still fail. For example, confusing IDLE with CANCEL can disable a pending edit during a pause. The score uses every action on both histories, independently of the proxy.

Memoized search compares legal four-answer trees by the number of strict rank improvements at one replay, exact devices at two, then strict improvements at two. Break ties by Peak's leading and full weighted Gini scores, then seeded order. The Local tree is always feasible. At each actual purchase, ask only the winning question and proceed according to the observed answer. The ledger charges every label independently and records input ticks. Question planning costs extra CPU.

The guarantee covers early exact successes on a deterministic device satisfying its drawing. It gives no guarantee on individual pairs, layouts with false drawings, other baselines or budgets four and eight. Without a drawing, V9 delegates directly to V8, where Targeted and Local coincide with Myopic. Stress tests an untrusted drawing. The [independent checker](v9-audit.md) reconstructs the deployments and branch commitments. The [behavior report](../runs/v9-behavior.json) separates exact changes from changes between two imperfect controllers.

## Opt in

The [application adapter](../targeted_replay.py) keeps the earlier call signatures. The default is V7. Diagram trust alone selects V8. Use both flags only when the device and sensor schedule satisfy the [registered conditions](../PROTOCOL-v9.md). In this small example the public drawing and hidden wiring come from a development fixture. Replace the fixture callbacks with real terminal-answer providers for the same contract.

~~~python
from challenge.learn import probe_word
from delta.campaign import bindings, answer
from targeted_replay import fit

seed, panel = 9001, "pulse"
key = bindings(seed, panel)  # fixture only, private to the answering device
def device(coord):
    state, port, probe = coord
    return answer(probe_word((state, key[port]), probe))

models, log = fit(answer, device, seed, [1, 2], panel, ["targeted"],
                  trusted_layout=True, guarded_edits=True)
print(log["layout"], log["arms"]["targeted"]["order"])
~~~

The public order is fixed by `delta.replay.layout(seed, panel)`. The example uses 72 trusted answers and four paid answers on a single nested path. Passing both arms would buy two separate paths. For a device without a verified diagram, leave the existing interface in its default mode.
