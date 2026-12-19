# How much does a public diagram help?

The [previous comparison](../VERDICT-v7.md) showed an advantage over Peak on scheduled windows. Myopic can already plan around the second question of a replay. With an anonymous device, no screen and 24 equiprobable assignments, only two outcomes per question are possible among the 24 leaders. Two questions separate at most four groups. Each group's first surviving leader is exactly right for one device. Myopic reaches that limit. A longer horizon cannot improve expected one-replay **exact recovery** there. Some wrong controllers can still pass particular histories, so this argument does not bound the clean-pair rate.

## Information in a connector

The [experiment](../PROTOCOL-v8.md) adds a public fact about which commands travel together. For example, if the sockets are printed in order 4, 5, 6, 8, a Ring installation may look like this.

| Unknown offset | Port 4 | Port 5 | Port 6 | Port 8 |
|---:|---|---|---|---|
| 0 | ARM | CANCEL | SWAP | IDLE |
| 1 | CANCEL | SWAP | IDLE | ARM |
| 2 | SWAP | IDLE | ARM | CANCEL |
| 3 | IDLE | ARM | CANCEL | SWAP |

Every socket can have any of the four commands. Yet knowing that a socket is CANCEL implies that the next one in the drawing must be SWAP. The drawing reduces uncertainty about the whole wiring from 24 possibilities to four. It is additional information. The three structured conditions have the same marginal assignment distribution as Cold and less uncertainty conditional on the diagram. The Stress condition tests what happens when this information is unreliable.

The predictor remains deliberately fixed. Even with the diagram available to all selectors, the predictor considers every program consistent with the answers. The deployed controller is still the **first** surviving program of highest weight. Simply separating the four drawing-compatible candidates can leave earlier, incompatible candidates in front of them. An informative question may remove these competitors without distinguishing any two supported candidates. Counting nonempty supported leaves would give the wrong objective.

## Protected planning

For each of the four possible devices, simulate Myopic using program votes and the public menu. Record its predicted program at answers two and four. The [planner](../apex/replay.py) has access only to hypothetical responses and the buyer's own actual answers. It does not read Myopic's ledger.

For a candidate checkpoint leaf, find the first leader among **all** survivors. For each supported truth in that leaf, the deployed leader must be that truth or exactly the one Myopic would choose for it. If the check passes, credit one recovery when the winner belongs to the supported set, zero otherwise. Consider each available partition, sum the best feasible continuations of its answer branches and maximize the ordered pair of recovery counts, first at answer two then at four. Break ties by Peak's Gini scores and menu order. Simulating Myopic is itself a feasible plan. Prior purchases are constant on their branch. The menu contains equivalent constant alternatives. The independent audit checks the actual coordinates, their tie order and the exclusion of earlier purchases.

This proves a conditional property. On a supported deterministic device, each focal deployment matches Myopic byte for byte or is correct on every reachable history. No previously clean pair can become incorrect there. The argument does not cover a false diagram, noise, other controls or later budgets. Local drops the protection and plans one unit at a time, using the same diagram and deployed first survivor. It can excel at one replay while sacrificing particular successes.

## Counterfactual calculation

The [enumerator](../tools/apex_bounds.py) uses the independently implemented predictor. It reads the public menu seeds and evaluates all four mounts for each drawing, without reading any campaign labels, scores or hidden mounts. Each column below gives exact successes at one / two replays among **10,240 opportunities per row**. These are descriptive counts over hypothetical devices. The [empirical test](../VERDICT-v8.md) instead samples one device per seed and measures behavior on pairs of histories.

| Diagram | Myopic | Protected optimum | Unprotected four-answer optimum |
|---|---:|---:|---:|
| Ring | 1,711 / 6,810 | 3,113 / 10,240 | 5,120 / 10,240 |
| Tile | 1,711 / 6,824 | 3,166 / 10,240 | 5,120 / 10,240 |
| Paired | 1,765 / 6,725 | 3,745 / 10,116 | 5,099 / 10,240 |

The last column optimizes both checkpoints lexicographically with no protection. Its first count bounds Local, which optimizes that checkpoint alone. Its second count assumes advance planning of later replies. The guarantee has a measurable price at one replay.

The solver also examines every socket order and allows a separate Myopic tie decision in each branch, even where the same shuffled menu would force a common order. This gives a superset of possible tie outcomes. The 24 orders yield six distinct sets of four devices per connector. For Ring and Tile there are 104 distinct mappings from supported truths to Myopic deployments across the two checkpoints. In all 104 cases the protected optimum recovers **all four** devices after four answers. For Paired, 103 distinct mappings yield three or four recoveries. Some one-replay mappings permit no exact recovery under protection.

[Raw counts](v8/bounds.json) store each vector in the order Myopic, protected, unprotected, with two entries per method. The relaxed tie patterns are possible constraints, not frequency weights. Only the menu counts use registered menu frequencies. [Regression tests](../tests/test_apex_bounds.py) compare the computed totals with actual purchases for every mount of two development drawings.
