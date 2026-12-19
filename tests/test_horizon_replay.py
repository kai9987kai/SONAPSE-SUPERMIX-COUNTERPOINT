from itertools import permutations
import unittest

import numpy as np

from challenge import learn
from frontier.campaign import answer
from frontier.stats import _intervals
from horizon import replay, stats
from horizon.campaign import bindings, translate
from pinpoint import replay as old


def call(seed,panel,arms=replay.ARMS,budgets=(1,2,4,8)):
    key = bindings(seed,panel)
    def reply(q):
        s,e,j = q
        return answer(learn.probe_word((s,key[e]),j))
    return replay.fit(answer,reply,seed,budgets,panel,arms)


class HorizonTests(unittest.TestCase):
    def test_historical_fit_and_identical_entropy(self):
        pairs = (("entropy","entropy"),("previous","targeted"),("random","random"))
        for panel in ("standard","lean"):
            for seed in (6001,6057,6131):
                trained,log = call(seed,panel)
                original,prior = old.fit(answer,seed,(1,2,4,8),panel,tuple(b for _,b in pairs))
                self.assertEqual(log["common"],prior["common"])
                for a,b in pairs:
                    for k in ("labels","order"):
                        self.assertEqual(log["arms"][a][k],prior["arms"][b][k])
                    for unit in (1,2,4,8):
                        self.assertEqual(trained[unit][a],original[unit][b])

    def test_nested_no_free_answers(self):
        for panel,n in replay.COMMON.items():
            a,history = call(6002,panel)
            b,limited = call(6002,panel,("targeted",),(1,))
            self.assertEqual(a[1]["targeted"],b[1]["targeted"])
            self.assertEqual(len(history["common"]),n)
            self.assertEqual(history["arms"]["targeted"]["labels"][:2],
                             limited["arms"]["targeted"]["labels"])
            for log in history["arms"].values():
                self.assertEqual(len(log["labels"]),16)
                self.assertEqual(len(set(map(tuple,log["order"]))),16)
                self.assertEqual(sorted(log["remaining"],reverse=True),log["remaining"])
                self.assertGreater(min(log["remaining"]),0)

    def test_device_scoring_is_a_column_relabeling(self):
        rows,_ = call(6141,"shuffled",("entropy",),(1,))
        original = rows[1]["entropy"]
        for p in permutations((4,5,6,8)):
            key = list(range(9))
            for i,j in zip((4,5,6,8),p):
                key[i]=j
            scored = translate(original,key)
            for i,row in enumerate(scored):
                self.assertEqual(row[9:],original[i][9:])
                for j,k in enumerate(key):
                    self.assertEqual(row[k],original[i][j])

    def test_simulated_greedy_coverage_and_planner(self):
        # Evaluate all 24 leading assignments, including the original ordering.
        sig = tuple(tuple(answer(p+q) for q in learn.PROBES) for p in learn.ACCESS)
        lib = replay.library(sig,False)
        rules,programs,mass,top,tree = lib
        self.assertEqual((len(programs),len(top)),(840,24))
        all_ids = np.arange(len(mass))
        known,_ = replay.schedule(6001,"cold")
        menu = [(s,e,j) for s,e in learn.EDGES for j in range(3) if (s,e) not in known]
        replay.Random(6001 ^ 0x51A7).shuffle(menu)
        protect = replay.recoverable(menu,lib,all_ids)
        observed = {a:[0,0] for a in ("entropy","targeted")}
        for i,k in enumerate(top):
            for arm in observed:
                choices = menu.copy()
                ids = all_ids
                for cost in range(1,5):
                    if len(ids)>1:
                        q = replay.choose(arm,choices,None,sig,lib,ids,cost,protect)
                        choices.remove(q)
                        s,e,j = q
                        col = rules[programs[:,e],s,j]
                        ids = ids[col[ids]==col[k]]
                    if not cost%2 and ids[mass[ids].argmax()]==k:
                        observed[arm][cost//2-1] |= 1<<i
        self.assertEqual(tuple(observed["entropy"]),protect)
        best = max(tree.choices((1<<24)-1,4,protect).values())
        self.assertEqual(tuple(x.bit_count() for x in observed["targeted"]),best[:2])
        self.assertEqual(sum((x&y).bit_count() for x,y in zip(protect,observed["targeted"])),best[2])

    def test_historical_bootstrap_equivalence(self):
        rand = np.random.default_rng(26)
        for k in (2,45):
            panels = [rand.integers(-1,2,size=(k,19),dtype=np.int8)[np.arange(64)%k] for _ in range(4)]
            args = (panels,[1]*4,sum(a.sum(0) for a in panels),256,333,341)
            self.assertEqual(stats._intervals(*args),_intervals(*args))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            call(6001,"unknown")
        with self.assertRaises(ValueError):
            call(6001,"cold",("other",))
        with self.assertRaises(ValueError):
            replay.fit(lambda w:0,None,6001,[1],"calibration")
