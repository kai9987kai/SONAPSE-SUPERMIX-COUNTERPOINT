"""V8 isolation, proof obligations, cost parity and backwards compatibility."""
from itertools import permutations
import unittest

import numpy as np

from apex import replay, stats
from apex.campaign import bindings, translate
from challenge.learn import probe_word
from counterpoint.export import encode
from frontier.campaign import answer
from prism import replay as original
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
    def test_support_and_marginals(self):
        for panel in ("ring","tile","paired"):
            seen = []
            for order in permutations(replay.PORTS):
                rows = replay.layouts(panel,order)
                self.assertEqual(len(set(rows)),4)
                if panel!="paired":
                    for slot in zip(*rows):
                        self.assertEqual(sorted(slot),list(replay.PORTS))
                seen.extend(rows)
            self.assertEqual(sorted(seen),sorted(list(permutations(replay.PORTS))*4))
            for seed in range(8001,8193):
                roles = tuple(bindings(seed,panel)[e] for e in replay.PORTS)
                self.assertIn(roles,replay.layouts(panel,replay.layout(seed,panel)))
        with self.assertRaises(ValueError):
            replay.layouts("ring",[4]*4)

    def test_safety_for_every_mount(self):
        for panel in ("ring","tile","paired"):
            for seed in (8001,8002,8003,8004):
                drawing = replay.layout(seed,panel)
                opening = set()
                for roles in replay.layouts(panel,drawing):
                    key,models,log = fit(seed,panel,["targeted","myopic"],[1,2],roles)
                    opening.add(tuple(log["arms"]["targeted"]["order"][0]))
                    for rows in models.values():
                        if rows["targeted"]!=rows["myopic"]:
                            self.assertFalse(product(translate(rows["targeted"],key))[1])
                self.assertEqual(len(opening),1)

    def test_old_purchases_and_deployments(self):
        arms = ["myopic","peak","entropy","random"]
        budgets = [1,2,4,8]
        for panel in original.COMMON:
            key,models,log = fit(8011,panel,replay.ARMS,budgets)
            _,before,record = fit(8011,panel,arms,budgets,old=True)
            self.assertEqual(log["common"],record["common"])
            self.assertEqual(log["layout"],[])
            for arm in replay.ARMS:
                source = "myopic" if arm in ("targeted","local") else arm
                self.assertEqual(log["arms"][arm],record["arms"][source])
                for b in budgets:
                    self.assertEqual(encode(translate(models[b][arm],key)),
                                     encode(translate(before[b][source],key)))

    def test_no_unpaid_filter_and_no_cross_arm_evidence(self):
        for panel in replay.STRUCTURED:
            key,models,log = fit(8007,panel,replay.ARMS,[1,2,4,8])
            _,short,other = fit(8007,panel,["targeted"],[1])
            self.assertEqual(short[1]["targeted"],models[1]["targeted"])
            self.assertEqual(other["arms"]["targeted"]["order"],
                             log["arms"]["targeted"]["order"][:2])
            _,_,ordinary = fit(8007,"cold",["myopic","peak","entropy","random"],[1,2,4,8],
                               tuple(key[e] for e in replay.PORTS),True)
            for name,record in ordinary["arms"].items():
                self.assertEqual(log["arms"][name],record)
            for record in log["arms"].values():
                self.assertEqual(record["remaining"][0],840)
                self.assertEqual(len({tuple(q) for q in record["order"]}),16)
        for seed in range(8001,8009):
            first = [fit(seed,p,["targeted"],[1])[2]["arms"]["targeted"]["order"][0]
                     for p in ("ring","stress")]
            self.assertEqual(first[0],first[1])
            self.assertEqual(bindings(seed,"cold"),bindings(seed,"stress"))

    def test_repeated_tables_keep_seed_weights(self):
        rng = np.random.default_rng(888)
        cells = np.repeat(stats.CELLS,7)
        scores = rng.random((4,len(cells)))<.5
        flags = np.packbits(scores,axis=1)
        x,y = [0,1,0,1,2,2,2,2,2],[2,3,2,3,0,0,0,0,1]
        for a,b in [(x,y),(x,x)]:
            self.assertEqual(stats.compare(flags,a,b,cells,111,8),
                             stats.contrast(scores[a],scores[b],cells,111,8))
