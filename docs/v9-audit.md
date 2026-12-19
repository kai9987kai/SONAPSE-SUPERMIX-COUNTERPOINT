# Independent V9 evidence audit

Run the [checker](../tools/audit_delta.py) from the project root after the
campaign seals. It reads the run and prints JSON. Keep the output outside
the sealed directory.

~~~powershell
python -B tools/audit_delta.py --run runs/v9
python -B -m unittest discover -s tests -p test_audit_delta.py -v
~~~

The checker uses NumPy, earlier independent audit modules and the
[CPT1 reader](../tools/verify_v2.py). It imports no training, generation,
scoring or campaign code. The [tests](../tests/test_audit_delta.py) compare
the independent calculations with the production implementations on small
fixtures. They include altered evidence and legal purchases that violate
the chosen policy.

## What was available to each buyer?

After checking file digests, source registration, checkpoints and the
validation selection record, the checker reconstructs the device, drawing,
common observations and seeded menu for each panel. Pulse and Blackout
share Tile's device. Duplex uses Paired and Rotary uses Ring. Pulse, Duplex
and Rotary restrict purchases 2 and 4 to armed flag reads. Blackout
restricts purchases 3 and 4 to register reads. The
[V8 checker](v8-audit.md) supplies the other eleven schedules.

The checker reconstructs all 840 programs and verifies each of the 24
leading wirings against the reference by a reachable product. Each buyer's
survivors depend only on the common labels and its own paid answers. The
drawing may guide purchases. Even a leader outside the drawing can win
the earliest maximum-weight deployment tie.

For every purchase the audit checks eligibility, uniqueness, policy choice,
seeded ties, the independent reference answer and remaining program count.
It checks label, distinct-word and tick costs, then compiles all 476 bytes
at budgets 1, 2, 4 and 8. The bytes must agree with the seed checkpoint
and its global table ID. The checker repeats validation at one replay for
every control and verifies each panel's winner.

## Does the plan protect Local?

The checker traverses Local's adaptive tree for every possible mounting
using only predicted replies. Local optimizes the number of exact
deployments after each two-answer unit under that unit's legal windows.
It gets credit for a leaf only when the earliest surviving leader is a
possible mounting. Myopic uses the same calculation with all leaders.

Targeted's four-answer search uses the two simulated Local deployments
for each possible mounting. At both checkpoints it must keep that
deployment or strictly improve the following rank.

| Rank | Agreement with the hypothetical device |
|---|---|
| 3 | Exact wiring |
| 2 | Both ARM and SWAP on the correct ports |
| 1 | ARM on the correct port, SWAP elsewhere |
| 0 | ARM on the wrong port |

For each feasible tree the checker gives 25 points per first-checkpoint
rank increase, 5 per exact recovery at the second checkpoint and 1 per
second-checkpoint rank increase. Each count is at most four. These weights
therefore reproduce the [registered priorities](../PROTOCOL-v9.md) exactly.
The checker independently traverses all four supported branches of the
selected tree and compares their total to the best feasible value.
Whenever the real device is supported, the actual paid deployments must
also agree with that branch.

Planning ties use Peak's collision score on leaders, then on all weighted
survivors, then seeded order. Entropy uses weighted collisions and Random
takes the first available question. The audit checks reversion to Peak
after four answers or a refuted drawing, and the sparse-rule fallback
when only one program survives. On panels without drawings, Targeted
and Local must match Myopic's entire transcript.

The JSON field `rank_transitions` counts actual Local-to-Targeted rank
changes on drawing panels. The field `focal_changes` separates identical
bytes, repairs, losses of exact controllers and changes where both
controllers remain incorrect. A change from rank 0 to rank 1 can still
lose on complete histories. Stress may supply a misleading drawing.
`stress_in_contract` counts the seeds where its actual device happens to
match one of the four proposed mountings.

## Which outcomes are checked?

The audit recomputes split digests, rejects repeats between splits and
compares complete V9 words with the sealed V2 through V8 evaluation
histories. It also checks training probes in displayed and canonical form.
For every pair it verifies a single differing cue, shared delay and
terminal answer types. For the [four new families](v9-cohort.md) it
parses the stages and checks edit patterns, cancellations, cue placement,
delays, terminal questions, orientation and balance. Each member must run
120–127 ticks with at least twelve active edits, twelve spent edits and
twelve adjacent edit pairs. The reference outputs must first differ on
the final tick.

Every distinct table is replayed through every tick of both histories.
The checker verifies terminal answers, first errors, family and tick totals
and exact equivalence. It expands table IDs back to the original seed
order for gains, discordances, wins, ties, losses and leave-one-out scores.
The primary score gives equal weight to Curtain, Hinge, Fuse and Phantom.

The checker recomputes all three pointwise 95% intervals for every contrast
with 2,000 paired draws. It uses the registered random streams, preserving
seed multiplicities and the first occurrence of each distinct layout
difference vector. It accumulates clean-pair counts per table and then
takes paired differences. Separate draws cover seeds, layouts within
families and the two together. The checker also inverts binomial tails and
recomputes consistency, strict and promotion decisions. `replicated`
requires both Pulse and Blackout to pass against Local at both budgets.
`universal` requires all fifteen panels.

The production command `python -B -m delta verify --run runs/v9` additionally
regenerates the cohorts from their keys and reruns the original policies.
