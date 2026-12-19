# Independent V8 evidence audit

After the campaign has sealed, run the following from the project root.

~~~powershell
python -B tools/audit_apex.py --run runs/v8
python -B -m unittest discover -s tests -p test_audit_apex.py -v
~~~

The [checker](../tools/audit_apex.py) reads the archive and prints JSON. It
uses NumPy, earlier independent audit code and the [CPT1 reader](../tools/verify_v2.py).
It imports no learner, campaign, cohort generator, scorer or bootstrap code.
The [tests](../tests/test_audit_apex.py) use small synthetic fixtures to compare
with the production code and reject altered evidence.

## Does a drawing affect a prediction?

The checker reconstructs the four possible mountings from each public
drawing. It independently generates the hidden mounting for Ring, Tile and
Paired, and the shuffled device for Stress. Stress and Cold share the device
and the ordered questions. The [V7 checker](v7-audit.md) supplies the seven
earlier schedules, including their initial observations and restricted
sensor windows.

The [independent predictor](v6-audit.md) builds all 840 programs. Each of its
24 initial leaders maps to a different wiring. The checker verifies all 24
matches using a reachable product with the reference. A controller uses
only the common observations and that policy’s own paid replies. A drawing
never removes candidates. Even a leader excluded by the drawing can win
the earliest maximum-weight tie. After each purchase the checker compares
the surviving count. At each of the four budgets it regenerates all 476
bytes of the controller in canonical order and checks the checkpoint, table
ID and global archive.

## Did the policies buy the specified questions?

The checker rebuilds every terminal response using the independent reference.
Only the bracketed device event is translated. It checks both the displayed
and canonical words for overlap with evaluation, rejects repeats and
out-of-window purchases, and recomputes label, distinct-word and event costs.

* **Myopic** gets a score for each first question by enumerating every
  possible answer group among the leading programs. For each group it
  independently takes the best second question in the scheduled window.
  At the second step it scores the actual surviving branch.
* **Local** uses the same two-question calculation. Each leaf scores one
  only if its earliest surviving leader matches a possible mounting.
* **Targeted** simulates Myopic over all 24 assignments on the Cold menu.
  For each allowed mounting the checker records the two programs Myopic
  would deploy. It then checks the four-question tree by excluding branches
  that would change a protected deployment without exactly recovering
  that mounting. The objective is five times the number of exact recoveries
  after the first replay plus the number after the second. With four
  mountings the second count cannot offset a single first-replay gain.
  This independently implements the [registered](../PROTOCOL-v8.md)
  priority between checkpoints.
* **Peak** minimizes collisions among leaders, then among all weighted
  survivors. **Entropy** uses the latter alone. Planning ties use Peak.
  **Random** takes the first available question. Exact ties always follow
  seeded menu order.

A repeated observation would be constant among survivors. The checker
uses equivalent partitions for planning and checks the actual coordinate
after excluding purchases. It checks the switch to Peak when a drawing
is refuted or the first two units end. For single-program states it rebuilds
the larger sparse rule catalog and checks the fallback Gini ranking. For
each panel without a drawing it replays Myopic and verifies equality of
the entire Targeted and Local transcripts before reusing that calculation.

## Which changes were safe?

At one and two replays the checker compares the actual Targeted and Myopic
controllers. The JSON field `focal_changes` separates identical bytes
(`unchanged`), exact repairs of an incorrect prediction (`repaired`) and
different bytes with both controllers exact (`both_exact`). A failed
repair stops the audit for every supported device. For an incorrect
Stress drawing the checker separately counts changes that lose an exact
controller (`lost_exact`) or replace an incorrect controller with another
incorrect controller (`both_wrong`). The field `stress_in_contract`
counts coincidentally correct drawings. A repair can tie on a finite
sample.

## Which outcomes are recomputed?

The checker verifies registration and file digests, checkpoint order,
one-replay validation scores and the selected control. It tests disjointness
of the V8 splits, one differing cue per pair, shared delay and terminal
answer types. In the four new families it requires 120–127 ticks, matching
reference outputs before the final action, and at least ten each of active,
spent and adjacent edits per history.

The checker runs every distinct table on every tick of both histories,
including actions after the first error. It verifies terminal and first-error
bytes and all family counts. It restores every seed’s weight for paired
effects, discordant outcomes, leave-one-out estimates, wins, ties, losses
and exact binomial bounds. It uses the recorded bootstrap endpoints to
check the consistency, strict and promotion decisions. The JSON also
reports whether Ring and Tile both pass and whether every panel passes.

Run `python -B -m apex verify --run runs/v8` to regenerate layouts, check
history reuse across earlier campaigns, replay the production policies
and recompute bootstrap intervals.
