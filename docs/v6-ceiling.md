# How many Cold devices can two replays identify?

This post-run diagnostic fixes a question order, then gives equal weight to
all 24 permutations of the four unknown device commands. It counts how many
learned controllers agree with their devices on **every possible history**.
Each replay purchases two terminal answers.

| Replays | Answers | Best possible | Targeted in both witness orders | Peak for any tie order | Entropy for any tie order |
|---:|---:|---:|---:|---:|---:|
| 1 | 2 | 4/24 | 4/24 | 4/24 | 4/24 |
| 2 | 4 | 16/24 | 16/24 | 16/24 | 6/24–7/24 |

After one replay, Entropy already reaches the upper bound. After two, a
best possible policy identifies nine or ten more devices than Entropy.
Peak reaches the same ceiling as Targeted in this analysis. The result
cannot isolate an advantage of deeper planning over Peak.

## Why one answer gives at most two branches

The [independent predictor reconstruction](v6-audit.md) yields 840
compatible programs before any Cold device probes. The 24 with highest
weight are tied. The [checker](../tools/horizon_ceiling.py) verifies a
one-to-one correspondence between these leaders and the 24 bindings by
testing every pairing for equivalence from reset.

The answer alphabet has three symbols. Across the leading programs,
342 of the 462 eligible questions have a constant response and the other
120 have two possible responses. Ignoring the response names leaves 12
distinct informative partitions. Restricting the leaders to any subset
cannot increase the number of responses to one question.

Each nonempty leaf retains a highest-weight program, and the common
predictor deploys the first such survivor in its fixed enumeration.
Each leaf therefore identifies exactly one binding. A binary tree can have
at most four leaves after two answers and 16 after four. Exhaustive search
confirms both limits are attainable. At each step, the checker maximizes
the sum of the best leaf counts on each response branch. A repeated
question cannot help because its answer is already fixed on that branch.
A four-level tree reaching 16 leaves necessarily reaches four leaves at
its second level as well.

## Why the Entropy range is tight

Entropy computes weighted disagreement over **all** compatible programs.
The checker retains every surviving program and its original mass when
computing that split. A question can distinguish lower-weight programs
while leaving all leading candidates together. Such a question still
consumes a purchase. Peak breaks ties on the leading-program split using
the full weighted disagreement.

The checker minimizes and maximizes recovery over all tied greedy choices
at each node. Those bounds allow ties to be resolved independently in
different branches. To check attainability with one fixed order throughout,
menu seeds 0 and 5 each run across every binding. The number of leader
groups after consecutive answers is 2, 4, 6, 6 for seed 0 and 2, 4, 7, 7
for seed 5. These orders attain both outer bounds. The [tests](../tests/test_horizon_ceiling.py)
also run the production policies on all 24 devices under each order.

## Scope and reproduction

This is a finite exact-identification calculation for the Cold setup,
conditional on a fixed question order independent of the hidden binding.
A controller can solve a finite pair while failing elsewhere. The 1,024
training seeds also vary both bindings and menus. The fractions here
neither bound clean-pair accuracy nor prescribe the observed fraction of
exact controllers in the benchmark. They supply no new held-out data.

From the project root, run

~~~powershell
python -B -m tools.horizon_ceiling
python -B -m unittest discover -s tests -p test_horizon_ceiling.py -v
~~~

The first command writes JSON to standard output and reads no campaign
artifacts. Its interval for Entropy is the range across tie choices, with
both endpoints witnessed. It is not a statistical confidence interval.
