"""V11 invariants. Never open a locked split or draw a private evaluation mount."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from balance import replay as v10
from challenge.domain import IDLE, QUERY_A, RESET, table, trace
from challenge.learn import probe_word
from counterpoint.io import packed
from sentinel import batch, cohort, practice, replay, scoring, stats, storage, survey
from sentinel.training import answer,bindings


def acquire(seed,panel,arms,engine=replay,budgets=(1,2),mount=None):
    key = bindings(seed,panel)
    if mount:
        for e,role in zip(replay.PORTS,mount,strict=True):
            key[e] = role
    calls = []
    def device(q):
        calls.append(q)
        s,e,j = q
        return answer(probe_word((s,key[e]),j))
    results,log = engine.fit(answer,device,seed,budgets,panel,arms)
    if len(calls)!=engine.COMMON[panel]-72+2*max(budgets)*len(arms):
        raise AssertionError("unpaid label")
    return results,log


class Purchasing(unittest.TestCase):
    def test_existing_arms_and_schedules(self):
        for p in v10.COMMON:
            old,prior = acquire(922,p,v10.ARMS,v10,(1,2,4,8))
            new,current = acquire(922,p,replay.ARMS,budgets=(1,2,4,8))
            self.assertEqual(prior["common"],current["common"])
            for a in v10.ARMS:
                name = "balanced" if a=="targeted" else a
                self.assertEqual(prior["arms"][a],current["arms"][name],(p,a))
                for b in old:
                    self.assertEqual(old[b][a],new[b][name],(p,b,a))

    def test_same_policy_when_alone_and_nested(self):
        for p in ("pulse","blackout","eclipse","outage","stress","cold"):
            a,first = acquire(1978,p,replay.ARMS,budgets=(1,2,4,8))
            for arm in replay.LEARNED:
                b,second = acquire(1978,p,[arm],budgets=(1,))
                self.assertEqual(a[1][arm],b[1][arm])
                for key,size in (("order",2),("labels",2),("remaining",3)):
                    self.assertEqual(first["arms"][arm][key][:size],second["arms"][arm][key])

    def test_protected_deployments_all_mounts(self):
        _,sig,actions = survey.setup(answer)
        candidates = survey.programs(sig,actions)
        for seed in (523,2027,4021):
            for p in survey.PANELS:
                for wiring in replay.layouts(p,replay.layout(seed,p)):
                    exact = candidates[replay.ORDERS.index(wiring)]
                    out,_ = acquire(seed,p,("targeted","standard","guarded","mean","local"),mount=wiring)
                    for b,row in out.items():
                        for ref in ("guarded","local"):
                            if row[ref]==exact:
                                for arm in replay.LEARNED:
                                    self.assertEqual(row[arm],exact,(seed,p,b,arm))

    def test_catalog_missing_preserves_guarded(self):
        self.assertEqual(replay.select(2,"pulse","targeted","missing",(None,4,[1,4])),1)
        policy = replay.policy()
        self.assertEqual(policy["count"],survey.COUNT)
        for p,contexts in policy["policies"].items():
            self.assertEqual(sum(policy["counts"][p].values()),survey.COUNT)
            for commands in contexts.values():
                for arm in ("targeted","standard"):
                    self.assertEqual(sum(w for _,w in commands[arm]),replay.SCALE)
                    self.assertTrue(all(i>=0 and w>0 for i,w in commands[arm]))

    def test_guarded_windows_for_new_panels(self):
        for name,base in replay.EXTRA.items():
            self.assertEqual(replay.windows(437,name),replay.windows(437,"blackout"))
            self.assertEqual(bindings(437,name),bindings(437,base))
            self.assertEqual(replay.layout(437,name),replay.layout(437,base))

    def test_checks_have_exact_factor(self):
        _,sig,actions = survey.setup(answer)
        tables = survey.programs(sig,actions)
        rows = practice.checks()
        self.assertEqual(len(set(rows)),32)
        self.assertEqual(len({bytes(cohort.inspection(k)) for k in range(32)}),32)
        masks = np.stack(list(practice.masks(tables,rows)))
        self.assertTrue(masks[0].all())
        self.assertEqual(masks.sum(1).tolist(),replay.policy()["practice"]["audits"])
        for i,program in enumerate(tables):
            def run(word):
                q = 0
                output = []
                for x in word:
                    q,y = program[q][x]
                    output.append(y)
                return bytes(output)
            scripts = [cohort.inspection(k) for k in range(32)]
            correct = [run(w)==trace(w) for w in scripts]
            self.assertEqual(correct,masks[i].tolist())
            for x in range(0,32,5):
                for y in range(0,32,7):
                    pair = scripts[x]+scripts[y]
                    self.assertEqual(run(pair)==trace(pair),correct[x] and correct[y])


class Cases(unittest.TestCase):
    def test_cues_and_rejections(self):
        self.assertEqual(len(set(cohort.CELLS)),42)
        for c in cohort.INSPECTED:
            groups = [cohort.draw("unit-421",c,j) for j in range(64)]
            result = cohort.audit(groups,c,64)
            self.assertEqual(result["ordered_checks"],64)
            altered = deepcopy(groups)
            word = altered[0]["words"][0]
            word[word.index(RESET)-1] = IDLE
            with self.assertRaises(ValueError):
                cohort.audit(altered,c,64)
            altered = deepcopy(groups)
            altered[-1]["words"][1][-1] = RESET
            with self.assertRaises(ValueError):
                cohort.audit(altered,c,64)

    def test_exact_factorial(self):
        for c in cohort.INSPECTED:
            for j in range(32):
                self.assertEqual(sorted(cohort.order("unit-421",c,j)),list(range(1024)))
        self.assertEqual(len({cohort.predecessor(i) for i in range(32768)}),32768)

    def test_late_error_and_one_byte_boundary(self):
        words = [[IDLE]*i+[QUERY_A] for i in (254,255,256,278)]
        groups = [dict(cell="probe",words=[x,x]) for x in words]
        damaged = table()
        damaged[0][QUERY_A] = (0,1)
        b = batch.Batch(groups)
        scores,cases = b.score(damaged)
        self.assertEqual(cases.dtype,np.dtype("<u2"))
        self.assertEqual(cases[:,0,1].tolist(),[254,255,256,278])
        self.assertEqual(scores["probe"]["complete"],0)
        valid = b.score(table())[1]
        self.assertTrue((valid[:,:,1]==65535).all())
        self.assertEqual(scoring.masks(np.stack([cases,valid])).tolist(),[2]*4)

    def test_collision_detection(self):
        index = storage.HistoryIndex()
        example = cohort.draw(917,"amend",0)
        index.register([example])
        self.assertEqual(index.check()["fresh_distinct"],5)
        index.rehearsal([bytes(cohort.split(example)[0])])
        with self.assertRaises(ValueError):
            index.check()
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"a.json.gz"
            path.write_bytes(packed([example]))
            self.assertEqual(list(storage.old_groups(path)),[example])

    def test_grouped_bootstrap_matches_expansion(self):
        rng = np.random.default_rng(703)
        flags = {c:rng.integers(0,8,64,dtype=np.uint32) for c in cohort.PRIMARY}
        a = rng.integers(0,3,98,dtype=np.uint8)
        b = rng.integers(0,3,98,dtype=np.uint8)
        w = stats.seed_weights(len(a),111,901)
        total,samples,discord,n = stats.sample_pairs(flags,cohort.PRIMARY,3,111,901)
        x,y = [stats.outcomes_for(t,3,w,total,samples) for t in (a,b)]
        for (unit,trials),t in ((x,a),(y,b)):
            self.assertTrue(np.array_equal(unit,total[t]))
            self.assertTrue(np.array_equal(trials[:,0],samples[:,t].sum(1)))
            self.assertTrue(np.array_equal(trials[:,1],(samples[:,t]*w).sum(1)))
            self.assertTrue(np.array_equal(trials[:,2],w@unit))
        by = {}
        for c,mask in flags.items():
            truth = scoring.unpack_masks(mask,3)
            by[c] = float((truth[:,a]-truth[:,b]).mean())
        row,_ = stats.contrast(a,b,x,y,discord,n,by,np.array([1,0,0]),cohort.PRIMARY)
        self.assertAlmostEqual(row["gain"],sum(by.values())/4)
        self.assertEqual(row["wins"]+row["ties"]+row["losses"],len(a))
