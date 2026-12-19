# Independent evidence audit for COUNTERPOINT 5

After the campaign is sealed, run from the project root

```powershell
python tools/audit_pinpoint.py --run runs/v5
```

The [audit](../tools/audit_pinpoint.py) is read-only. It requires NumPy and
the archived project, including registered source files. It uses the
independent [CPT1 interpreter and product search](../tools/verify_v2.py)
and earlier evidence readers. It imports no acquisition method, layout
generator, campaign runner or bootstrap implementation.

## Checks

1. **Provenance.** The audit starts with the receipt, checks file membership
   and hashes, compares registration and configuration, and follows training
   checkpoints through validation selection to the acquisition record. Local
   hashes and timestamps provide a consistency check within the archive.
2. **Supervision.** It rebuilds the seed's base questions and screened
   coordinates. Standard starts with 153 replies. Lean starts with the same
   first 99. Every unit adds two replies. The audit checks allowed coordinates,
   random and predictive ordering, terminal answers, unique words, ticks and
   the prefix used for each budget. Matched and Refit must share a transcript,
   as must Targeted and Steer.
3. **Controller identity.** `tables.bin` contains each 476-byte controller once.
   The audit traverses seed, panel, budget and arm slots in order. Each
   controller ID must agree with both its first appearance and the bytes in
   the seed checkpoint. Duplicate table entries, unreferenced tables and
   discarded successor observations fail. The independent product search
   checks every recorded reachable-state count and shortest disagreement.
4. **Selection.** For both panels the audit executes the one-unit controls
   tick by tick on the saved validation histories. It recomputes the winner
   from complete pairs, then terminal pairs, then control order.
5. **Locked outcomes.** Each twin has one differing input, a common idle tail
   and the same final question. The reference checks the labels, including
   one missing answer in each unknown and partial pair. The audit consumes
   `cases.gz` one table at a time, checking terminal answers and first-error
   indices for internal consistency and comparing recoverable counts with
   `scores.json.gz`. It preserves a packed bit for every primary pair.
6. **Inference.** The audit expands table IDs back to their original seed
   positions. A controller shared by many seeds retains each occurrence.
   It recomputes per-seed gains, omitted-seed estimates, discordant pair
   counts, family gaps, both sets of win/tie/loss counts and the exact
   one-sided binomial bounds. It checks both [consistency tests](v5-stats.md)
   and the promotion decision against the archived bootstrap endpoints.

## Scope

The first-error archive cannot identify later incorrect ticks. The full
campaign verifier reruns locked controllers, checks exact tick accuracy,
reconstructs the acquisition heuristics and regenerates bootstrap intervals.
Use that verifier alongside this independent check. Neither procedure creates
another experimental replicate.

The focused tests use hand-written toy histories and include corrupt tables,
truncated records, altered counts and numerical boundary checks.

```powershell
python -m unittest discover -s tests -p test_pinpoint_audit.py
python -m unittest discover -s tests -p test_pinpoint_stats.py
```
