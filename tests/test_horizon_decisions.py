"""The assignment explorer separates simulations from archived observations."""
from itertools import permutations
import unittest

from challenge.domain import EVENTS
from counterpoint.io import ROOT, digest, unpack
from tools.horizon_decisions import ARMS, SLOTS, build, simulate


class DecisionTests(unittest.TestCase):
    def test_reject_missing_setup(self):
        with self.assertRaises(ValueError):
            simulate(6001, [])

    @unittest.skipUnless((ROOT/"runs/v6-dev/receipt.json").exists(), "development evidence required")
    def test_enumeration_and_observed_path(self):
        run = ROOT/"runs/v6-dev"
        result = build(run,6001)
        self.assertEqual(result["receipt"],digest(run/"receipt.json"))
        rows = result["rows"]
        self.assertEqual({tuple(r["bindings"]) for r in rows},
                         set(permutations(EVENTS[x] for x in SLOTS)))
        log = unpack(run/"6001/labels.json.gz")["cold"]
        fact = rows[result["actual"]-1]
        self.assertEqual(fact["bindings"],[EVENTS[log["bindings"][i]] for i in SLOTS])
        for arm in ARMS:
            self.assertEqual(fact[arm]["remaining"],log["arms"][arm]["remaining"][:5])
            for step in (1,2):
                groups = {}
                for row in rows:
                    trace = row[arm]
                    self.assertEqual(len(trace["questions"]),4)
                    prefix = tuple(tuple(q) for q in trace["questions"][:step*2])
                    groups.setdefault(prefix,[]).append(row["id"])
                # One and only one MAP survivor is right per reachable reply branch.
                for ids in groups.values():
                    self.assertEqual({rows[i-1][arm]["inferred"][step-1] for i in ids},
                                     {min(ids)})
