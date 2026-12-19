"""Safety, information access, pilot parity and paired inference."""
from itertools import permutations
import unittest

import numpy as np

from challenge.learn import probe_word
from frontier.campaign import answer
from horizon import replay as old
from prism import replay, stats
from prism.campaign import bindings, translate
from tools.verify_v2 import product


def fit(seed, panel, ports, arms, budgets):
    key = list(range(9))
    for e,k in zip(replay.PORTS,ports):
        key[e] = k
    reads = []
    def ask(word):
        reads.append(word)
        return answer(word)
    def device(q):
        s,e,j = q
        return ask(probe_word((s,key[e]),j))
    result,log = replay.fit(ask,device,seed,budgets,panel,arms)
    expected = replay.COMMON[panel]+2*max(budgets)*len(arms)
    if len(reads)!=expected:
        raise AssertionError("uncharged oracle call")
    return key,result,log


class PlannerTest(unittest.TestCase):
    def test_safety_across_every_hidden_binding(self):
        for panel in replay.COMMON:
            increments = [0,0]
            for ports in permutations(replay.PORTS):
                key,fit_rows,_ = fit(7001,panel,ports,["targeted","peak"],[1,2])
                for b,group in fit_rows.items():
                    if group["targeted"]!=group["peak"]:
                        self.assertEqual(product(translate(group["targeted"],key))[1],[])
                        increments[b-1] += 1
            if panel=="cold":
                self.assertEqual(increments,[0,0])

    def test_prefix_and_arm_isolation(self):
        for panel in replay.COMMON:
            key = bindings(7011,panel)
            ports = [key[e] for e in replay.PORTS]
            _,full,record = fit(7011,panel,ports,replay.ARMS,[1,2,4,8])
            _,short,log = fit(7011,panel,ports,["targeted"],[1])
            self.assertEqual(short[1]["targeted"],full[1]["targeted"])
            self.assertEqual(log["arms"]["targeted"]["order"],
                             record["arms"]["targeted"]["order"][:2])
            self.assertEqual(record["common"],log["common"])
            if panel in ("shuffled","cold"):
                def device(q):
                    s,e,j = q
                    return answer(probe_word((s,key[e]),j))
                before,prior = old.fit(answer,device,7011,[1,2,4,8],panel,["peak","entropy","random"])
                for arm,data in prior["arms"].items():
                    self.assertEqual(record["arms"][arm],data)
                    for b in full:
                        self.assertEqual(full[b][arm],before[b][arm])

    def test_duplicated_table_weights(self):
        rng = np.random.default_rng(728)
        for n in (3,64):
            cells = np.repeat(stats.CELLS,n)
            scores = rng.random((4,len(cells))) < 0.75
            flags = np.packbits(scores,axis=1)
            a = [0,0,1,1,2,0,0,0,1,1]
            b = [3,3,1,0,0,3,2,3,1,1]
            for x,y in [(a,b),(a,a),([2]*10,[0]*10)]:
                dense = stats.contrast(scores[x],scores[y],cells,311,9)
                self.assertEqual(stats.compare(flags,x,y,cells,311,9),dense)

    def test_invalid_request(self):
        with self.assertRaises(ValueError):
            replay.fit(answer,answer,9,[9],"scan")
        with self.assertRaises(ValueError):
            replay.fit(lambda w:0,answer,9,[1],"scan")
        with self.assertRaises(ValueError):
            replay.schedule(9,"wrong")
