# What the planner optimizes

[Try the 24 assignments](../demo/decisions.html) · [Read the protocol](../PROTOCOL-v6.md) · [Inspect the code](../horizon/replay.py)

## The shared decision

Each learner sees a history prefix, an update and a readout. Only the terminal answer is supplied. Every candidate program predicts the answer deterministically. Remove incompatible programs, retain the original weights on the others and deploy the first remaining program with maximum weight. A readout can rule out many low-weight candidates without changing which program would be deployed.

Entropy uses all candidate weights. For a proposed question it sums the weights in each possible reply group. It maximizes the square of total weight minus the sum of squared group weights. This is proportional to the probability that two independent draws disagree. The implementation retains the original V5 name for this weighted Gini score.

## Why plan across checkpoints?

Suppose two questions put the same number of leading candidates into separate groups. One could leave two groups that are easy to distinguish next time. The other might leave an unresolved set that requires additional answers. A strategy that only scores the current split cannot see that difference.

The [planner](../horizon/replay.py) considers programs tied at the highest remaining weight. Call these the leaders. Each is an alternative interpretation of the observed data. There are 24 initial leaders in the device problem. Every leaf containing one or more leaders identifies exactly one of them because the shared predictor breaks ties in a fixed order. The number of nonempty leaves therefore equals the number of leading assignments recovered if each were the true one.

For each question, partition the leaders by their predicted reply. Recursively choose the best continuation for each group. The first two replays use the following order of preference.

1. Recover as many leading assignments as possible after two answers.
2. Among ties, recover as many as possible after four.
3. Among remaining ties, prefer recovering assignments that greedy Entropy also recovers. Count overlap at both checkpoints.
4. Prefer fewer expected successor-state mistakes at the nearest checkpoint. Compare the table chosen at each leaf to each leader there, summing over states and events.
5. Resolve remaining ties by full weighted Gini and then the same seeded question order.

After receiving an actual answer, discard the inconsistent programs and continue on that branch. After the second unit, each new unit plans two answers. A unique leader leaves no tie to break, so the policy uses full Gini until only one program remains. The [original fallback](../focus/replay.py) can then test the larger rule catalog. Every purchase still costs an answer.

## What is simulated?

The retention preference simulates Entropy on candidate replies. It never asks the teacher for those answers and never reads the actual Entropy training log. If an apparent leader is wrong, there is no guarantee that retaining the greedy solution for other leaders helps. Choosing a plan with more identifiable assignments can also change which individual assignments are identified.

The [assignment explorer](../demo/decisions.html) fixes one seed and its question ordering. For each of the 24 leading Cold programs, it supplies that program’s predicted device answers to both policies. Each starts from the same recorded 72 setup readings. After all branches have been simulated, the tool identifies the actual device key and checks its path against the archived labels, candidate counts and controller bytes. The remaining 23 paths are hypothetical. The resulting assignment counts are conditional on one question ordering and are separate from the benchmark.

## What the controls isolate

* **Previous** uses V5's two-answer objective and includes candidates of every weight in its score.
* **Peak** uses greedy Gini among just the leaders, with full weighted Gini to break ties. A small gap to Peak suggests that focusing on the leaders explains much of the gain.
* **Random** purchases the same number of individually shuffled coordinates.

The [independent auditor](v6-audit.md) checks the common fit and the actual weighted choices. Full numerical verification replays the adaptive policy. No result here establishes an advantage in domains with different update operations, different candidate weights or noisy answers.
