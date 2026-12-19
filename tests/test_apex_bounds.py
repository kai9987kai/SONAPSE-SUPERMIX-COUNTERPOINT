"""Counterfactual reasoning must agree with paid policies on every mount."""
import unittest

from apex import replay
from apex.campaign import translate
from challenge.learn import probe_word
from frontier.campaign import answer
from tools.apex_bounds import survey
from tools.verify_v2 import product


class Certificate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seeds = [8001,8002]
        cls.data = survey(cls.seeds)["panels"]

    def test_four_answer_ceiling_under_tie_relaxation(self):
        for name in ("ring","tile"):
            row = self.data[name]
            self.assertEqual(row["protected_range"][1],[4,4])
            self.assertEqual(row["unprotected"],[4,8])
            self.assertEqual(row["distinct_drawings"],6)

    def test_counts_from_all_paid_paths(self):
        for panel,row in self.data.items():
            solved = {arm:[0,0] for arm in ("myopic","targeted","local")}
            for seed in self.seeds:
                for mount in replay.layouts(panel,replay.layout(seed,panel)):
                    key = list(range(9))
                    for p,c in zip(replay.PORTS,mount):
                        key[p] = c
                    def device(q):
                        s,e,j = q
                        return answer(probe_word((s,key[e]),j))
                    models,_ = replay.fit(answer,device,seed,[1,2],panel,list(solved))
                    for b,group in models.items():
                        for arm,table in group.items():
                            solved[arm][b-1] += int(not product(translate(table,key))[1])
            self.assertEqual(row["protected"],solved["targeted"])
            self.assertEqual(row["myopic"],solved["myopic"])
            self.assertEqual(row["unprotected"][0],solved["local"][0])
            self.assertGreaterEqual(row["unprotected"][1],solved["local"][1])
