"""V9 isolation, proof obligations, cost parity and backwards compatibility."""
from itertools import permutations
import unittest

import numpy as np

from delta import replay, stats
from delta.campaign import bindings, translate
from challenge.learn import ACCESS, PROBES, probe_word
from frontier.campaign import answer
from apex import replay as original
from tools.verify_v2 import product


def fit(seed, panel, arms, budgets, roles=None, old=False):
    key = bindings(seed,panel)
    if roles is not None:
        for e,r in zip(replay.PORTS,roles):
            key[e] = r
    reads = []
    def counted(word):
        reads.append(word)
        return answer(word)
    def device(coord):
        s,e,j = coord
        return counted(probe_word((s,key[e]),j))
    engine = original if old else replay
    models,log = engine.fit(counted,device,seed,budgets,panel,arms)
    assert len(reads) == replay.COMMON[panel]+2*max(budgets)*len(arms)
    return key,models,log


class Drawings(unittest.TestCase):

    def test_menus_and_prefix(self):
        for panel,source in replay.SCHEDULED.items():
            seed = 9002
            key,models,log = fit(seed,panel,replay.ARMS,[1,2,4,8])
            self.assertEqual(key,bindings(seed,source))
            self.assertEqual(log["layout"],replay.layout(seed,source))
            base = original.windows(seed,source)
            windows = replay.windows(seed,panel)
            for k,window in enumerate(windows):
                if panel=="blackout" and k in (2,3):
                    wanted = [q for q in base[k] if q[2]!=2]
                elif panel!="blackout" and k in (1,3):
                    wanted = [q for q in base[k] if q[2]==2 and q[0]>=9]
                else:
                    wanted = list(base[k])
                self.assertEqual(list(window),wanted)
            for name,arm in log["arms"].items():
                self.assertEqual(arm["remaining"][0],840)
                self.assertEqual(len(set(map(tuple,arm["order"]))),16)
                for coord,menu in zip(arm["order"],windows):
                    self.assertIn(tuple(coord),menu)
            for name in ("targeted","local"):
                _,short,trace = fit(seed,panel,[name],[1])
                self.assertEqual(trace["arms"][name]["order"],log["arms"][name]["order"][:2])
                self.assertEqual(short[1][name],models[1][name])

    def test_v8_compatibility(self):
        for panel in original.COMMON:
            arms = replay.ARMS[1:] if panel in original.STRUCTURED else replay.ARMS
            for seed in (9001,9005):
                self.assertEqual(fit(seed,panel,arms,[1,2,4,8]),
                                 fit(seed,panel,arms,[1,2,4,8],old=True))

    def test_protection_for_every_mount(self):
        # Check semantics on the actual compiled tables without using ranks().
        def rank(rows,key):
            table = translate(rows,key)
            if not product(table)[1]:
                return 3
            def correct(port):
                for s,p in enumerate(ACCESS):
                    for suffix in PROBES:
                        state = s
                        for event in (port,)+suffix:
                            state,y = table[state][event]
                        if y != answer(p+(port,)+suffix):
                            return False
                return True
            return 1+int(correct(6)) if correct(4) else 0
        changed = set()
        for panel in replay.STRUCTURED:
            if panel=="stress":
                continue
            for seed in (9001,9002,9003,9004):
                exact = [0,0]
                opening = set()
                for mount in replay.layouts(panel,replay.layout(seed,panel)):
                    key,models,log = fit(seed,panel,["targeted","local"],[1,2],mount)
                    opening.add(tuple(log["arms"]["targeted"]["order"][0]))
                    for b,row in models.items():
                        a,c = [rank(row[arm],key) for arm in ("targeted","local")]
                        if row["targeted"]!=row["local"]:
                            self.assertGreater(a,c)
                            changed.add(b)
                        if b==1:
                            exact[0] += int(a==3)
                            exact[1] += int(c==3)
                self.assertEqual(len(opening),1)
                self.assertEqual(*exact)
        self.assertEqual(changed,{1,2})

    def test_no_private_mount_at_opening(self):
        for seed in (9001,9002):
            first = [fit(seed,p,["targeted"],[1])[2]["arms"]["targeted"]["order"][0]
                     for p in ("ring","stress")]
            self.assertEqual(first[0],first[1])
        for panel in replay.SCHEDULED:
            for order in permutations(replay.PORTS):
                self.assertEqual(len(set(replay.layouts(panel,list(order)))),4)
            with self.assertRaises(ValueError):
                replay.fit(answer,lambda _:0,9001,[1],panel)

    def test_repeated_tables_keep_seed_weights(self):
        rng = np.random.default_rng(888)
        cells = np.repeat(stats.CELLS,7)
        scores = rng.random((4,len(cells)))<.5
        flags = np.packbits(scores,axis=1)
        x,y = [0,1,0,1,2,2,2,2,2],[2,3,2,3,0,0,0,0,1]
        for a,b in [(x,y),(x,x)]:
            self.assertEqual(stats.compare(flags,a,b,cells,111,8),
                             stats.contrast(scores[a],scores[b],cells,111,8))
