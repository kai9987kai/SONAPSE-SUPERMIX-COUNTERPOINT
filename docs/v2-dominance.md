# Where does each controller win?

A controller solves a history only if **every action** agrees with the pending-edit reference, starting at row zero. This offline diagnostic compares the sets of solved individual histories for targeted replay and a peer. It uses all finite words over the 13 event IDs, including histories outside the paired benchmark. It does not change the registered metric, comparator or training.

## Reading the comparison

| Targeted alone correct | Peer alone correct | Interpretation |
|---|---|---|
| Found | Found | Each solves a history the other misses. The sets are incomparable. |
| Found | Absent | Targeted solves a strict superset of the peer's histories. |
| Absent | Found | The peer solves a strict superset of targeted's histories. |
| Absent | Absent | The two sets of correct histories are equal. Their wrong answers may still differ. |

Of **280** comparisons (10 seeds × 4 update counts × 7 peers), **229** are incomparable, **44** equal, **7** strict supersets for targeted and **0** strict supersets for peers. Counts describe this finite collection of fitted tables. Repeated tables and related training schedules make these dependent comparisons.

At 16 updates versus predictive completion, seven seeds are incomparable, two have equal sets and only seed 211 yields a strict superset for targeted. That seed tied on the registered shifted pairs. The history `FLIP_A, QUERY_A` explains how the sets can still differ. Without a committed write, the correct answer is UNKNOWN. Targeted returns UNKNOWN while predictive returns RIGHT.

For seed 113 at 16 updates, each method has a different shortest win.

* `SET_A0, ARM, SWAP, QUERY_B` moves the zero into B. Targeted answers LEFT and predictive answers UNKNOWN.
* `SET_A1, SWAP, QUERY_A` leaves A unchanged because no ARM preceded the swap. Predictive answers RIGHT and targeted answers UNKNOWN.

## Why the search is exact

Every shortest witness has a prefix on which both programs are correct. Otherwise either both have already failed and no extension can qualify, or the prefix already distinguishes them. Explore triples of reference, targeted and peer memory states breadth first. Enqueue only jointly correct steps, once per distinct successor triple. The same triple always has the same possible future behavior. Iterating event IDs from 0 to 12 chooses the lexicographically first shortest word in each direction. After all reachable jointly correct triples are exhausted, any missing direction is impossible. There are at most 18³ triples, regardless of the history length. There is no search timeout or truncation.

## Reproduce offline

~~~sh
python -I -S tools/trace_dominance.py --run runs/v2 --out build/dominance.json
python -m unittest discover -s tests -p test_trace_dominance.py
~~~

The standard-library program checks the sealed run's file digests and reads the saved CPT1 tables. The JSON array keys are `seed`, `budget`, `peer`, `targeted` and `other`. The last two hold event IDs for the corresponding exclusive win, or null for exact absence. See [event definitions](v2-task.md) and [paired results](v2-diagnostics.md).
