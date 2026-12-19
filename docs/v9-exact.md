# When a regression is unacceptable

There are two different goals here. Improving the **average** score allows losses on some histories. Preserving **every** clean history for every supported device imposes a much tighter constraint. The registered V9 experiment measures the first. This supplemental analysis and optional API cover the second. They were added after registration and play no part in the benchmark decision.

## A short counterexample for every change between imperfect controllers

Under the current predictor a supported device always has its true program in the leading tier. The deployed leader is therefore one of 24 assignments of the four commands. Translation back to canonical commands permutes those 24 controllers. The [inclusion check](../tools/delta_inclusion.py) verifies the full set of canonical byte strings for each of the 24 devices and checks the reference by reachable-product equivalence.

For an ordered pair of imperfect programs, search the joint states of reference, old and new in breadth-first order. Ignore an edge if the old program makes an error. If the new program errs on a remaining edge, the path is a history the old program handles cleanly and the new one fails. Otherwise enqueue each new joint state once.

All **506 ordered pairs** of distinct imperfect programs have a counterexample of seven events or fewer. The [witness file](v9/inclusion.json) uses A, C, S, I for the predicted effects on ARM, CANCEL, SWAP and IDLE in that order. The [test](../tests/test_delta_inclusion.py) replays the witnesses using the direct task semantics. This concerns the full legal event language. The counterexamples need not belong to any particular test family.

On valid diagrams Local already maximizes the one-replay exact count. Retaining every exact success leaves no way to add a new one. Changing one wrong program into a different wrong program necessarily loses some history, by the finite check above. Thus an across-history guarantee against Local at one replay forces exactly the **same deployments**. A different set of questions may still leave better choices for replay two.

## Optional exact repairs

[The conservative planner](../safe_replay.py) requires the same program as Local or the correct program for each supported device after both checkpoints. Subject to those requirements it maximizes exact recoveries at two replays and breaks ties by Peak. The Local tree itself is feasible. The algorithm can change the opening purchase while preserving the first deployment. It never spends labels for a second learner. Answers that eliminate every supported device raise an error. Some misleading diagrams can remain consistent with the few observed answers. Only use the guarantee where the drawing is actually correct.

Use the callbacks in [the application example](v9-planning.md) with the following call.

~~~python
from targeted_replay import fit_safe
models, log = fit_safe(answer, device, seed, [1, 2], panel, trusted_layout=True)
~~~

The function supports the seven reliable connector schedules and budgets one and two. The existing `fit` interface, higher budgets and historical policies remain available.

## Separate device test

Take the first eight public menu seeds per drawing order starting at 80001. This selects 192 distinct seeds through 80403 by public orientation alone. Cross all 24 orders with all four mountings and these eight menus per order. Each row has 768 device trials, including repeated assignments and different seeded question orders. The [test program](../tools/safe_mounts.py) evaluates actual compiled bytes against Local, with exactness determined on the entire reachable product. No campaign histories or scores are inputs.

| Schedule | Identical after 1 | Local exact after 2 | Optional exact after 2 | Repairs |
|---|---:|---:|---:|---:|
| Pulse | 768 | 480 | 480 | 0 |
| Blackout | 768 | 419 | 426 | 7 |
| Duplex | 768 | 610 | 618 | 8 |
| Rotary | 768 | 604 | 618 | 14 |
| Ring | 768 | 750 | 750 | 0 |
| Tile | 768 | 764 | 768 | 4 |
| Paired | 768 | 739 | 768 | 29 |

The [result](v9/safe-mounts.json) records 62 exact repairs across 5,376 second deployments. Every other deployment matched Local byte for byte. This demonstrates an attainable tradeoff on this grid. It supplies no new estimate of the registered clean-pair gain. The [independent tests](../tests/test_safe_replay.py) additionally check optimal choices, Peak ties, every paid prefix and invalid contract handling on separate fixtures.

~~~sh
python -B -m tools.delta_inclusion
python -B -m tools.safe_mounts
python -B -m unittest discover -s tests -p test_safe_replay.py
python -B -m unittest discover -s tests -p test_delta_inclusion.py
~~~
