"""Regression, supervision and risk tests for the eight-budget study."""
from copy import deepcopy
import unittest

import numpy as np

from challenge.learn import ACCESS, PROBES
from counterpoint.io import read
from focus import replay
from focus.campaign import CONFIG, answer, audit_log, model_bytes
from frontier.replay import fit as old_fit


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = read(CONFIG)
        cls.seed = 4009
        cls.tables, cls.log = replay.fit(answer, cls.seed, cls.cfg["budgets"])
        cls.sig = tuple(tuple(answer(p+q) for q in PROBES) for p in ACCESS)

    def test_legacy_bytes_and_questions_across_curve(self):
        controls = ("targeted","weighted","random","prior","predictive")
        old, log = old_fit(answer, self.seed, self.cfg["budgets"], controls)
        self.assertEqual(log["common"], self.log["common"])
        for arm in controls:
            now = "frontier" if arm == "targeted" else arm
            self.assertEqual(log["arms"][arm], self.log["arms"][now])
            for b in old:
                self.assertEqual(old[b][arm], self.tables[b][now])

    def test_paired_information(self):
        self.assertEqual(self.cfg["arms"], list(replay.ARMS))
        costs = audit_log(self.log, self.seed, self.cfg)
        self.assertEqual(self.log["arms"]["refit"], self.log["arms"]["weighted"])
        for b in self.cfg["budgets"]:
            self.assertEqual({v["labels"] for v in costs[str(b)].values()}, {153+2*b})
        self.assertEqual(len(model_bytes(self.tables,self.cfg)), 476*9*8)
        forged = deepcopy(self.log)
        forged["arms"]["refit"] = deepcopy(self.log["arms"]["joint"])
        with self.assertRaisesRegex(ValueError,"refit"):
            audit_log(forged,self.seed,self.cfg)

    def test_no_lookahead_or_cross_method_dependency(self):
        for arm in ("targeted","refit","joint","matched"):
            calls = []
            def ask(word):
                calls.append(word)
                return answer(word)
            tables, log = replay.fit(ask,self.seed,[2],(arm,))
            self.assertEqual(len(calls),157)
            self.assertEqual(tables[2][arm],self.tables[2][arm])
            for k in ("labels","order"):
                self.assertEqual(log["arms"][arm][k],self.log["arms"][arm][k][:4])

    def test_risk_agrees_with_explicit_hypothetical_refits(self):
        rules, base = replay.catalog(self.sig)
        mass = replay.acquisition_mass(self.sig)
        self.assertEqual(len(set(map(bytes,rules))),94)
        self.assertTrue(np.all(base[:-1] >= base[1:]))
        self.assertTrue(np.any(mass != base))
        ids = tuple(range(3,len(base),6))
        estimate = replay.infer(self.sig,ids,"targeted")
        for s in range(18):
            for j in range(3):
                gain, total = 0, sum(mass[t] for t in ids)
                for t in ids:
                    consistent = [k for k in ids if rules[k,s,j] == rules[t,s,j]]
                    def error(k):
                        return sum(tuple(u) != tuple(v) for u,v in zip(rules[t],rules[k]))
                    gini = 1-sum(mass[k] for k in consistent)/total
                    gain += mass[t] * (error(ids[0])-error(consistent[0]) + 0.01*gini)
                self.assertAlmostEqual(estimate[s,j],gain/total,places=10)

    def test_independent_seeds_and_balanced_axes(self):
        cfg = self.cfg
        self.assertEqual(len(set(cfg["seeds"])),256)
        previous = set(read(CONFIG.with_name("frontier-v3.json"))["seeds"])
        self.assertFalse(set(cfg["seeds"]) & (previous | set(cfg["dev_seeds"])))
        self.assertEqual(len({cfg[k]["key"] for k in ("development","validation","locked")}),3)
        self.assertEqual(cfg["required"],[4,8])
        self.assertEqual(cfg["primary"],4)

    def test_invalid_replies_and_requests(self):
        for budgets in ([],[0],[55]):
            with self.assertRaises(ValueError):
                replay.fit(answer,self.seed,budgets)
        with self.assertRaisesRegex(ValueError,"terminal"):
            replay.fit(lambda w:0,self.seed,[1])
        with self.assertRaises(ValueError):
            replay.fit(answer,self.seed,[1],["missing"])
