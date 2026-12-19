# Independent V7 evidence audit

After the run is sealed, execute these commands from the project root.

~~~powershell
python -B tools/audit_prism.py --run runs/v7
python -B -m unittest discover -s tests -p test_audit_prism.py -v
~~~

The [audit](../tools/audit_prism.py) reads the archive and prints JSON.
It uses earlier independent audit utilities, NumPy and the [CPT1
reader](../tools/verify_v2.py). It imports no training, generation,
campaign, scoring or bootstrap code. The [small tests](../tests/test_audit_prism.py)
compare its computations with the production learner and scorer, then
deliberately alter menus, splits, counts and outcomes.

## Did the policies have the same choices?

The checker reconstructs all seven schedules. Each seed determines the
four-command permutation independently of the shuffled menu. The checker
rebuilds the starting readings, excludes every known coordinate, reconstructs
the first four windows and applies each policy's own purchase history. It checks
the exact setup and readout words, the one translated device command between
them, and each terminal reply. It rejects duplicate purchases, purchases outside
the window, held-out queries, and incorrect charges for labels, distinct words
or input ticks.

For each step with more than one candidate, the checker independently ranks
**Peak** and **Entropy**. For a fixed total mass, maximizing Gini disagreement
is equivalent to minimizing the sum of squared masses of the answer groups.
Peak first minimizes squared counts among the highest-weight survivors and
then uses squared masses over all survivors. Entropy uses the second quantity
alone. The earliest eligible minimizer must match the recorded purchase.
This includes windows in which every available split ties. Random always takes
the first remaining option. The full campaign replay checks the planning
methods and the directed policies' single-candidate fallback. A separate test
compares all 224 Peak and Entropy purchases on development seed 7011
with the original V6 selector, using each V7 window and each arm's own
evidence, including single-candidate fallbacks.

## Could an advantage come from changing the predictor?

The [independent V6 predictor](v6-audit.md) constructs the 840 candidate
assignments from the setup readings and stable edges. For every arm, it
filters these assignments using that arm's own answers. The audit checks
each surviving count. At every budget it selects the first maximum-weight
survivor, regenerates all 476 bytes in canonical command order, and checks
the checkpoint, archive and table ID. Byte-identical tables share evaluation
work. The analysis retains every seed's contribution.

The audit checks a stronger condition at **one and two replays**. For each
seed and panel, either Targeted deploys Peak's exact bytes or Targeted must
agree with the reference on every reachable history. The checker compares
each distinct controller with the reference by exploring their joint state
space from reset. An incorrect controller has a shortest counterexample.
The JSON field `focal_same_or_exact` gives counts for each budget and panel.

* `unchanged` means byte-identical controllers, whether correct or incorrect.
* `repaired` means Targeted is exact and Peak has a counterexample.
* `both_exact` allows different bytes when both are exact.

A repair need not yield a strict win on a finite sample. The product check
precludes a loss for those archived comparisons under the deterministic
device model. It gives no advantage guarantee at later budgets, on another
device population or against a different control.

## Can the outcomes be reproduced independently?

The audit checks the local freeze and file hashes, binds each checkpoint
to validation, recomputes one-replay validation scores and verifies each
winner. It checks the one-cue twins, shared delayed readout, per-family
sizes, disjoint V7 splits and terminal answer types. Unknown, Partial, Vacancy
and Occlusion each require one missing answer. All four new families must
have 120–127 ticks per history.

The checker executes every distinct controller **one tick at a time** across
all locked histories. It checks the raw terminal and first-error bytes and all
per-family totals, including errors after the first. It then reconstructs
paired gains, leave-one-out changes, discordant outcomes, seed wins, ties
and losses, and exact binomial bounds. It uses the saved bootstrap endpoints
to recompute the consistency, strict and promotion decisions. Run
`python -B -m prism verify --run runs/v7` to regenerate layouts, test for
history reuse with earlier runs, replay every policy and recompute the
bootstrap intervals. Both checks use the same archived experiment.
