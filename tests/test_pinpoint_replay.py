"""Budget, control parity, adaptive tree scoring and alternative semantics."""
from copy import deepcopy
from itertools import product
import unittest

import numpy as np

from challenge.domain import trace
from challenge.learn import ACCESS, PROBES
from counterpoint.io import read
from focus import replay as old
from pinpoint import replay
from pinpoint.campaign import CONFIG, answer, audit_panel


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed = 5012
        cls.cfg = read(CONFIG)
        cls.bs = cls.cfg["budgets"]
        cls.fits = {p:replay.fit(answer,cls.seed,cls.bs,p) for p in cls.cfg["panels"]}

    def test_matched_unchanged(self):
        models,log = old.fit(answer,self.seed,self.bs,("matched","targeted","weighted","predictive"))
        tables,new = self.fits["standard"]
        self.assertEqual(log["common"],new["common"])
        for a,v in log["arms"].items():
            arm = "previous" if a=="targeted" else a
            self.assertEqual(new["arms"][arm],v)
            for b in self.bs:
                self.assertEqual(tables[b][arm],models[b][a])

    def test_paid_prefix_and_independent_fit(self):
        self.assertEqual(self.fits["lean"][1]["common"],self.fits["standard"][1]["common"][:99])
        for panel,cfg in self.cfg["panels"].items():
            tables,log = self.fits[panel]
            costs = audit_panel(log,self.seed,self.cfg,cfg)
            for b in self.bs:
                self.assertEqual({v["labels"] for v in costs[str(b)].values()},{cfg["common"]+2*b})
            for a in replay.LEAN:
                calls = []
                def oracle(w):
                    calls.append(w)
                    return answer(w)
                solo,record = replay.fit(oracle,self.seed,[1],panel,(a,))
                self.assertEqual(len(calls),cfg["common"]+2)
                self.assertEqual(solo[1][a],tables[1][a])
                for k in ("labels","order"):
                    self.assertEqual(record["arms"][a][k],log["arms"][a][k][:2])
            forged = deepcopy(log)
            forged["arms"]["refit"] = forged["arms"]["random"]
            with self.assertRaises(ValueError):
                audit_panel(forged,self.seed,self.cfg,cfg)

    def test_objective_matches_explicit_tree(self):
        votes = np.array([[1,1,2,2,2,3],[1,2,3,2,1,3],[3,3,1,1,1,1],[2,1,1,1,1,1]])
        mass = np.array([7,1,5,3,4,6])
        def best(v, subset):
            return sum(max([mass[i] for i in subset if v[i]==y],default=0)
                       for y in (1,2,3))
        for depth in (1,2):
            result = replay.rank(votes,mass,depth==2,False)
            for v,x in zip(votes,result):
                parts = [np.flatnonzero(v==y) for y in (1,2,3)]
                value = (sum(max(best(other,g) for other in votes) for g in parts)
                         if depth==2 else best(v,range(len(v))))
                self.assertEqual(value,x//(mass.sum()**2+1))
                self.assertEqual(mass.sum()**2-sum(mass[g].sum()**2 for g in parts),
                                 x%(mass.sum()**2+1))

    def test_permuted_events(self):
        # A raw ID permutation keeps the transition grammar while changing
        # the output table. No mapping to these IDs is provided to the fit.
        for permutation in ((8,5,6),(6,8,5)):
            mapping = dict(zip((5,6,8),permutation))
            def renamed(w):
                return trace([mapping.get(x,x) for x in w])[-1]
            tables,_ = replay.fit(renamed,self.seed,[8],"standard",("targeted",))
            rows = tables[8]["targeted"]
            for prefix,x,suffix in product(ACCESS,range(9),PROBES):
                word = prefix+(x,)+suffix
                state = 0
                for symbol in word:
                    state,out = rows[state][symbol]
                self.assertEqual(out,renamed(word))

    def test_grammar_and_fallback(self):
        sig = tuple(tuple(answer(p+q) for q in PROBES) for p in ACCESS)
        kinds,checks = replay.primitives(sig)
        self.assertEqual(len(kinds),12)
        self.assertTrue(checks)
        repeated = np.zeros((9,94),bool)
        repeated[:,0] = True
        self.assertFalse(len(replay.candidates(sig,repeated)[0]))
        for panel in ("unknown","lean"):
            with self.assertRaises(ValueError):
                replay.fit(answer,self.seed,[1],panel,("predictive",))
