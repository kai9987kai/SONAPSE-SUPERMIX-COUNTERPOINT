"""Follow-up buyer invariants, paired job design and shared bootstrap."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from challenge.learn import probe_word
from counterpoint.export import encode
from counterpoint.io import read
from pooled import jobs, replay, stats, training
from sentinel import cohort, replay as original, storage, survey
from sentinel.training import answer, bindings


def trial(seed,panel,budgets,actual=None):
    key = bindings(seed,panel)
    if actual is not None:
        for e,role in zip(original.PORTS,actual,strict=True):
            key[e] = role
    queries,anchors = [],[]
    def anchor(word):
        anchors.append(word)
        return answer(word)
    def device(q):
        queries.append(q)
        s,e,j = q
        return answer(probe_word((s,key[e]),j))
    out,record = replay.fit(anchor,device,seed,budgets,panel,trusted_layout=True)
    if (tuple(anchors)!=training.ANCHORS or len(queries)!=2*max(budgets)
            or len(set(queries))!=len(queries) or queries!=list(map(tuple,record["order"]))):
        raise AssertionError("different budget")
    return out,record


class Buyer(unittest.TestCase):
    def test_full_and_early_prefixes(self):
        for panel in training.PANELS:
            for seed in (1623,5937,233):
                both,full = trial(seed,panel,(1,2))
                half,first = trial(seed,panel,(1,))
                later,end = trial(seed,panel,(2,))
                self.assertEqual(both,{**half,**later})
                self.assertEqual(full,end)
                self.assertEqual(first["remaining"],full["remaining"][:3])
                self.assertEqual(first["labels"],full["labels"][:2])
                self.assertEqual(first["order"],full["order"][:2])
                self.assertTrue(all(len(encode(table))==476 for table in both.values()))
                for q,offers in zip(full["order"],original.windows(seed,panel)):
                    self.assertIn(tuple(q),offers)

    def test_catalogue_guarantees_on_all_placements(self):
        _,sig,actions = survey.setup(answer)
        tables = survey.programs(sig,actions)
        for panel in training.PANELS:
            for seed in (1234,2487):
                for row in original.layouts(panel,original.layout(seed,panel)):
                    key = bindings(seed,panel)
                    for e,r in zip(original.PORTS,row,strict=True):
                        key[e] = r
                    def device(q):
                        s,e,j = q
                        return answer(probe_word((s,key[e]),j))
                    ref,_ = original.fit(answer,device,seed,(1,2),panel,("guarded","local"))
                    target,_ = trial(seed,panel,(1,2),row)
                    truth = tables[original.ORDERS.index(row)]
                    for b in ref:
                        if truth in ref[b].values():
                            self.assertEqual(target[b],truth)

    def test_bad_arguments_or_setup_do_not_contact_device(self):
        def reject(*_):
            self.fail("unexpected device call")
        for trusted,seed,panel,budgets in ((1,4,"pulse",(1,)),(True,True,"pulse",(1,)),
                (True,4,"ring",(1,)),(True,4,"pulse",()),(True,4,"blackout",(3,)),
                (True,4,"pulse",(False,)),(False,8,"pulse",(2,))):
            with self.assertRaises(ValueError):
                replay.fit(reject,reject,seed,budgets,panel,trusted_layout=trusted)
        with self.assertRaises(ValueError):
            replay.fit(lambda w:1,reject,8,trusted_layout=True)
        for invalid in (True,0,4,"1"):
            with self.assertRaises(ValueError):
                replay.fit(answer,lambda q:invalid,8,trusted_layout=True)

    def test_plan_mass_and_fallback(self):
        config = read(replay.POLICY)
        self.assertEqual(config["practice"],original.policy()["practice"]["sha256"])
        for panel in training.PANELS:
            self.assertEqual(replay.select(4,panel,"unknown",(None,1,[0,5,1])),2)
            self.assertEqual(set(config["policies"][panel]),set(original.policy()["counts"][panel]))
            for options in config["policies"][panel].values():
                self.assertEqual(sum(w for _,w in options),original.SCALE)
                self.assertTrue(all(i>=0 and w>0 for i,w in options))
            self.assertGreater(config["results"][panel]["margin"],0)

    def test_compact_records_and_changed_file(self):
        raw = training.record(6151)
        rows,ids = training.decode(raw*training.BLOCK)
        self.assertEqual(ids.shape,(256,2,2,7))
        self.assertTrue((ids<24).all())
        for j,panel in enumerate(training.PANELS):
            out,log = trial(6151,panel,(1,2))
            row = rows[0,j,0]
            for k in range(4):
                s,e,r,y,lo,hi = map(int,row[k*6:k*6+6])
                self.assertEqual(([s,e,r],y,lo+(hi<<8)),
                                 (log["order"][k],log["labels"][k][1],log["remaining"][k+1]))
            for b,table in out.items():
                blob = training.normalize(tuple(map(tuple,table)),tuple(bindings(6151,panel)))
                self.assertEqual(ids[0,j,b-1,0],training.tables()[blob])
        with TemporaryDirectory() as name:
            path = Path(name)/"piece.bin"
            training.match(path,raw,False)
            training.match(path,raw,True)
            with self.assertRaises(ValueError):
                training.match(path,raw[:-1],False)
        with self.assertRaises(ValueError):
            training.decode(raw*training.BLOCK+b"x")


class Crossover(unittest.TestCase):
    def test_matching_keeps_preceding_and_terminal_work(self):
        seen = storage.HistoryIndex()
        for on,off in jobs.PAIRED:
            checked = [cohort.draw(941,on,j) for j in range(32)]
            bare = [jobs.remove_checks(g,off) for g in checked]
            jobs.register(seen,checked,bare)
            for a,b in zip(checked,bare,strict=True):
                before,pair,x,y = cohort.split(a)
                self.assertEqual(a["delay"],b["delay"])
                self.assertEqual(len(pair),2)
                for u,v,w in zip(a["words"],b["words"],(x,y),strict=True):
                    self.assertEqual(v,([*before,12] if before else [])+w)
                    self.assertEqual(len(u)-len(v),sum(len(cohort.inspection(n)) for n in pair))
        self.assertEqual(seen.check()["fresh_distinct"],44*32)

    def test_both_outcomes_held_together(self):
        labels = dict(x=np.array([1,3,5,5],np.uint32),y=np.array([3,7,5,5],np.uint32))
        values,freq = jobs.patterns(labels,"x","y")
        self.assertEqual(sorted(freq),[1,1,2])
        self.assertEqual((freq@values)[:3].tolist(),[4,1,2])
        self.assertEqual((freq@values)[24:27].tolist(),[4,2,3])
        with self.assertRaises(ValueError):
            jobs.patterns(labels,"y","x")

    def test_shared_seed_and_job_draws(self):
        cfg = dict(seeds=20,pairs_per_family=4,draws=259,bootstrap_seed=987)
        ids = np.zeros((20,2,2,7),dtype=np.uint8)
        ids[:10,:,:,3:] = 1
        labels = {name:np.array([1,3,3,1],np.uint32) for pair in jobs.PAIRED for name in pair}
        totals,draw = stats.bootstrap(cfg,ids,labels)
        self.assertTrue(all(v[:2].tolist()==[4,2] for v in totals.values()))
        self.assertTrue(np.array_equal(draw[:,:2],draw[:,2:]))
        self.assertTrue(np.array_equal(draw[:,:,0],draw[:,:,1]))
        self.assertTrue((draw[...,0]==320).all())
        self.assertGreater(np.ptp(draw[...,3]),0)
        result = stats.analyze(cfg,ids,labels)
        row = result["single"]["panels"]["pulse"]["1"]["contrasts"]["pooled-guarded"]
        self.assertEqual((row["wins"],row["ties"],row["losses"],row["gain"]),(10,10,0,.25))
        self.assertIn("loss_upper",row["failed"])
        self.assertEqual(stats.decisions(result)["original"]["guarded"]["passed"],0)
        broken = deepcopy(result)
        del broken["single"]["panels"]["pulse"]["2"]
        with self.assertRaises(ValueError):
            stats.decisions(broken)
