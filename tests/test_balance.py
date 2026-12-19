"""V10 selector, old-policy parity, rehearsal isolation and late error tests."""
from copy import deepcopy
from itertools import permutations
import unittest

import numpy as np

from balance import cohort, practice, replay, stats
from balance.campaign import answer, bindings, translate
from challenge.domain import IDLE, QUERY_A, RESET, table, trace
from challenge.learn import ACCESS, PROBES, probe_word
from delta import replay as old, stats as original
from tools.verify_v2 import product
from targeted_replay import fit


def run(seed,panel,arms,budgets=(1,2),mount=None,engine=replay):
    key = bindings(seed,panel)
    if mount:
        for slot,e in zip(replay.PORTS,mount,strict=True):
            key[slot] = e
    calls = []
    def device(q):
        calls.append(q)
        s,e,j = q
        return answer(probe_word((s,key[e]),j))
    output,log = engine.fit(answer,device,seed,budgets,panel,arms)
    assert len(calls)==engine.COMMON[panel]-72 + 2*max(budgets)*len(arms)
    return key,output,log


class Planner(unittest.TestCase):
    def test_bank(self):
        labels = [tuple(answer(p+q) for q in (*PROBES,(11,))) for p in ACCESS]
        sig = tuple(row[:3] for row in labels)
        actions = tuple((a,b,x) for a,b,_,x in labels)
        world = replay.space(sig)
        legend = replay.roles(world,sig)
        profiles,record = replay.rehearsal(world,sig,actions)
        self.assertEqual(record["sha256"],"df685c4092127d5d37f6a902a5374ec4eb74835539e7349aec0144a6e170a3a4")
        self.assertEqual(record["distinct"],32768)
        self.assertEqual(len(profiles),24*24)
        self.assertEqual(set(legend),set(permutations(replay.PORTS)))
        for t in legend.values():
            self.assertEqual(profiles[t,t],(4096,)*4)
        # Direct comparison on fresh unlabelled inputs. Cover different role orders.
        tables = {k:world.compile(t.bit_length()-1,sig,actions) for k,t in legend.items()}
        pairs = practice.practice(tables[replay.PORTS],size=12,key=-11)
        self.assertTrue(all(w[0]==RESET for p in pairs for w in p))
        def predict(w,rows):
            s,out = 0,[]
            for e in w:
                s,y = rows[s][e]
                out.append(y)
            return out
        def identical(w,k):
            return predict(w,tables[k])==predict(w,tables[replay.PORTS])
        for k,vals in practice.agreement(tables,replay.PORTS,pairs).items():
            self.assertEqual(list(vals),[sum(all(identical(w,k) for w in p) for p in pairs[j:j+12])
                                         for j in range(0,len(pairs),12)])

    def test_all_legacy_paths(self):
        for panel in replay.COMMON:
            with self.subTest(panel=panel):
                _,new,a = run(11003,panel,replay.ARMS,[1,2,4,8])
                _,prior,b = run(11003,panel,old.ARMS,[1,2,4,8],engine=old)
                self.assertEqual(a["common"],b["common"])
                for arm in old.ARMS:
                    same = "guarded" if arm=="targeted" else arm
                    self.assertEqual(a["arms"][same],b["arms"][arm])
                    for budget in new:
                        self.assertEqual(new[budget][same],prior[budget][arm])
                if panel not in replay.STRUCTURED:
                    self.assertEqual(a["arms"]["targeted"],a["arms"]["myopic"])

    def test_supported_mounts_and_prefixes(self):
        for panel in replay.STRUCTURED:
            if panel=="stress":
                continue
            for seed in (11001,11007):
                openings = set()
                for mount in replay.layouts(panel,replay.layout(seed,panel)):
                    key,models,log = run(seed,panel,["targeted","local"],mount=mount)
                    order = log["arms"]["targeted"]["order"]
                    openings.add(tuple(order[0]))
                    _,single,path = run(seed,panel,["targeted"],[1],mount)
                    self.assertEqual(single[1]["targeted"],models[1]["targeted"])
                    self.assertEqual(order[:2],path["arms"]["targeted"]["order"])
                    for k,m in models.items():
                        exact = {a:product(translate(rows,key))[1]==[] for a,rows in m.items()}
                        if k==1:
                            self.assertEqual(exact["local"],exact["targeted"])
                        self.assertTrue(exact["targeted"] or not exact["local"])
                self.assertEqual(len(openings),1)

    def test_opt_in(self):
        for panel,kwargs in [("stress",dict(trusted_layout=True)),("pulse",{}),
                             ("pulse",dict(guarded_edits=True,trusted_layout=True)),
                             ("cold",dict(trusted_layout=True))]:
            with self.assertRaises(ValueError):
                fit(self.fail,self.fail,11002,[1],panel,balanced=True,**kwargs)
        key,models,log = run(11002,"pulse",["targeted"])
        def device(q):
            s,e,i = q
            return answer(probe_word((s,key[e]),i))
        self.assertEqual(fit(answer,device,11002,[1,2],"pulse",["targeted"],
                             balanced=True,trusted_layout=True),(models,log))

    def test_joint_objective(self):
        base = ((1,2,2),(2,1,1),(4,4,4))
        profiles = {(1,2):(100,)*4,(1,4):(200,)*4,(2,1):(200,)*4,
                    (2,4):(199,)*4,(1,8):(164,)*4}
        self.assertEqual(replay.utility(base,base,profiles),(0,0,1,0,0))
        self.assertEqual(replay.utility(((1,4,4),*base[1:]),base,profiles),(800,400,1,400,-2))
        self.assertIsNone(replay.utility(((1,4,8),*base[1:]),base,profiles))
        self.assertIsNone(replay.utility(((1,4,4),(2,4,1),base[2]),base,profiles))
        self.assertIsNone(replay.utility((*base[:2],(4,1,4)),base,profiles))


class Jobs(unittest.TestCase):
    def test_all_strata(self):
        for j in range(32):
            rows = [cohort.predecessor(i) for i in range(j,8192,32)]
            self.assertEqual(len(set(rows)),256)
            self.assertEqual(len(set((c,i%32) for c,i in rows)),128)
        rows = cohort.generate("locked",-10001,32)
        audit = cohort.audit(rows,"locked",32)
        self.assertEqual(audit["distinct_jobs"],384)
        for g in rows[-128:]:
            first,x,y = cohort.segments(g)
            self.assertEqual(sum(a!=b for a,b in zip(x,y,strict=True)),1)
            for word,suffix in zip(g["words"],(x,y),strict=True):
                self.assertEqual(trace(word),trace(first)+trace([RESET])+trace(suffix))
        for at in (0,-1):
            bad = deepcopy(rows)
            bad[-1]["words"][0][at] = RESET
            with self.assertRaises(ValueError):
                cohort.audit(bad,"locked",32)

    def test_late_offsets(self):
        for end in (126,127,128,200,253,254):
            w = [IDLE]*end+[QUERY_A]
            batch = cohort.Batch([dict(cell="late",words=[w,w])])
            rows = table()
            clean,good = batch.score(rows)
            self.assertEqual(int(good[0,0,1]),255)
            self.assertEqual(clean["late"]["complete"],1)
            bad = [list(row) for row in rows]
            bad[0][QUERY_A] = (0,1)
            summary,cases = batch.score(bad)
            self.assertEqual(int(cases[0,0,1]),end)
            self.assertEqual(summary["late"]["complete"],0)
            self.assertFalse(batch.paired(cases,"complete").any())
        with self.assertRaises(ValueError):
            cohort.Batch([dict(cell="late",words=[w+[IDLE],w])])

    def test_unchanged_statistics(self):
        rng = np.random.default_rng(703)
        names = np.repeat(cohort.REPLICATION,48)
        flags = rng.random((5,len(names)))<.63
        a,b = rng.integers(0,len(flags),size=(2,41))
        prior = original.contrast(flags[a],flags[b],names,313,1028)
        packed = np.packbits(flags,axis=1)
        result = stats.compare(packed,a,b,names,313,1028,cohort.REPLICATION)
        self.assertEqual(prior,result)
        self.assertEqual(original.gate(prior),stats.gate(result,cohort.REPLICATION))
        for w,t,l in ((79,900,21),(80,900,20),(81,900,19),(100,900,0),(99,901,0)):
            row = dict(wins=w,ties=t,losses=l,crossed95=[.01,.13],
                       by_cell={c:.025 for c in cohort.CELLS})
            self.assertEqual(original.gate(row),stats.gate(row))
            self.assertEqual(stats.gate(row)["consistent"],w>=80 and t==900)
            row["by_cell"]["blank"] = 0.
            self.assertFalse(stats.gate(row)["consistent"])


if __name__=="__main__":
    unittest.main()
