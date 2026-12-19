# Independent V6 evidence audit

Run these commands from the project root after the campaign is sealed.

~~~powershell
python -B tools/audit_horizon.py --run runs/v6
python -B -m unittest discover -s tests -p test_horizon_audit.py
~~~

The [audit](../tools/audit_horizon.py) reads the archive without modifying it.
It uses NumPy, the [independent CPT1 reader](../tools/verify_v2.py) and earlier
audit utilities. It imports no learner, question selector, campaign runner,
layout generator or bootstrap code. The [tests](../tests/test_horizon_audit.py)
also exercise the production learner against the independent calculations.

## Is the predictor really shared?

The audit constructs the 12 elementary operations directly on the anchor
responses. The stable setup edges and the multi-event readout constrain
the possible assignments. With separate device commands there are 840
distinct assignments before any screening answers. With the complete
access tree there are 120. The audit preserves enumeration order to resolve
ties. Each assignment has weight four raised to its number of operation
families, with one more in the exponent for having both binary writes.

Each possible answer identifies a set of compatible programs. The audit
represents each set as an integer with one bit per program. Starting from
the same evidence for all methods, the audit intersects those sets with
each method’s paid answers in order. It checks the surviving count after
every answer. At each budget the first maximum-weight survivor determines
the controller. The audit regenerates the entire 476-byte controller,
including readouts and reset, and requires exact agreement with the training
checkpoint and the archived table ID.

## Was Entropy given the same opportunity?

The checker rebuilds the eligible questions, initial observations, device
bindings and shuffled menu from the seed. Setup commands and readout probes
are canonical. On the shuffled and cold panels, only the single device
command between them changes meaning. The audit independently evaluates
that translated question and checks the stored device-side word and answer.
The same binding puts learned columns into canonical order for evaluation.

For every Entropy question with multiple surviving programs, the audit
groups their weights by answer and minimizes the sum of squared group
weights. This is equivalent to maximizing weighted Gini disagreement.
The earliest eligible maximizer in seeded menu order must match the
recorded purchase. Each known coordinate has a constant answer, so it
cannot beat a separating split. Once one program remains there is no split
to compare. The ordinary replay verifier checks that fallback path.

Every arm must buy two distinct eligible coordinates per unit without
repeating a coordinate later. The audit also verifies the random schedule,
the number of replies, distinct recorded words and total input ticks.

## What else is checked?

* **Registration.** The files and hashes must match the receipt, source
  freeze and registered settings. Every training checkpoint must precede
  the validation choice bound into the acquisition record.
* **Exactness.** The independent product search checks each distinct table’s
  reachable state count and shortest disagreement with the task reference.
  Each controller’s first occurrence must give the next table ID.
* **Selection.** The audit reconstructs validation scores for every one-replay
  control, ranking by complete pairs, then terminal pairs, then control order.
  Byte-identical programs can share a replay. Their seed contributions remain
  separate.
* **Evaluation.** The two members of each pair differ at one cue. They share
  an idle tail and terminal probe. Unknown, Partial and Vacancy must each
  have one missing terminal answer per pair. Each new primary history is
  120–127 ticks. The checker reads one block of final answers and first
  errors per table and compares all recoverable counts by family.
* **Decisions.** The paired estimates use every seed and the four new
  families at equal weight. The audit reconstructs point estimates,
  leave-one-out gains, discordant outcomes, win/tie/loss counts and the
  exact binomial bounds. It recomputes the strict, consistency and
  promotion decisions using the saved bootstrap endpoints.

## Scope

The first-error record omits later wrong actions. Full numerical replay
checks tick accuracy, reconstructs question selection for all methods,
regenerates test histories and recomputes intervals. Use the audit alongside
that replay. Agreement establishes consistency of the archived experiment.
It supplies no additional independent sample.
