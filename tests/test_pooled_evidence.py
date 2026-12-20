"""Test the independent checker, matched analysis and reader on development only."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from prepared_pooled import Plan,prepare
from tools import audit_pooled as audit
from tools import pooled_field as field
from tools import pooled_report as report
from tools import pooled_statistics as independent
from tools.check_prepared import recorded_setup
from pooled.stats import bootstrap

DEV = audit.ROOT/"runs/pooled-dev"
SAMPLE = audit.ROOT/"examples/v11/pooled-blackout-31019.json"
PIN = "ee20c1ee273e98ec379819b62da8acec697cbaec299b6ca23351c2eb8b57dd00"


def device_record():
    raw = gzip.decompress((DEV/"answers/31001.bin.gz").read_bytes())
    begin = (18*2+1)*len(audit.BUYERS)*audit.RECORD.size
    return raw[begin:begin+len(audit.BUYERS)*audit.RECORD.size]


class Field(unittest.TestCase):
    def test_reader_and_every_supported_placement(self):
        raw = prepare(recorded_setup(audit.read(DEV/"setup.json")),31019,"blackout",trusted_layout=True)
        self.assertEqual(raw,SAMPLE.read_bytes())
        plan = Plan(raw,PIN,31019,"blackout",trusted_layout=True)
        self.assertEqual(plan.order,(6,5,8,4))
        self.assertEqual([plan.step([2,1,2,2][:i]).remaining for i in range(5)],[840,480,420,232,144])
        self.assertEqual(plan.step([2,1]).cpt1,plan.step([2,1,2,2]).cpt1)
        self.assertEqual(len(plan.step([2,1]).cpt1),476)
        model,law = audit.predictor()
        installed,steps = field.validate(raw,model,law,31019,"blackout",
                                         audit.RECORD.unpack_from(device_record()))
        self.assertEqual(installed,b"\x01\x01")
        self.assertEqual(steps,len(json.loads(raw)["nodes"]))

    def test_reader_fails_closed(self):
        raw = SAMPLE.read_bytes()
        for seed,panel,trust in ((31019,"blackout",False),(31019,"pulse",True),
                                 (31020,"blackout",True),(31019,"cold",True)):
            with self.assertRaises(ValueError):
                Plan(raw,PIN,seed,panel,trusted_layout=trust)
        with self.assertRaises(ValueError):
            Plan(raw+b" ",PIN,31019,"blackout",trusted_layout=True)
        plan = Plan(raw,PIN,31019,"blackout",trusted_layout=True)
        for answers in ((True,), (0,), (2,1,2,2,1), (2,"1")):
            with self.assertRaises(ValueError):
                plan.step(answers)
        for k,v in (("policy","wrong"),("seed",31019.0),("order",[6,8,5,4]),
                    ("setup",[1]*72),("tables",[])):
            item = json.loads(raw)
            item[k] = v
            data = json.dumps(item).encode()
            with self.assertRaises(ValueError):
                Plan(data,sha256(data).hexdigest(),31019,"blackout",trusted_layout=True)
        for key,val in (("2",[12,5,2]),("21",[5,6,2])):
            item = json.loads(raw)
            item["nodes"][key][0] = val
            data = json.dumps(item).encode()
            with self.assertRaises(ValueError):
                Plan(data,sha256(data).hexdigest(),31019,"blackout",trusted_layout=True)

    def test_reconstruct_and_alter_a_paid_answer(self):
        model,law = audit.predictor()
        raw = device_record()
        ticks = np.zeros((2,2,7),np.int64)
        ids,missing = audit.inspect_device(model,law,31019,"blackout",raw,ticks)
        self.assertEqual(missing,0)
        self.assertEqual(ids[::7],b"\x01\x01")
        self.assertTrue((ticks[0,1]>ticks[0,0]).all())
        for offset in (3,4,24,25,26+9):
            altered = bytearray(raw)
            altered[offset] ^= 1
            with self.assertRaises(ValueError):
                audit.inspect_device(model,law,31019,"blackout",altered,ticks)


class Diagnostics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg,cls.ids,dev = audit.registration(DEV)
        if not dev:
            raise ValueError("requires development")
        cls.observations = independent.outcomes(DEV,cls.cfg["pairs_per_family"])

    def test_draws_through_nondivisible_chunk_boundaries(self):
        labels = {key:(bits@(1<<np.arange(24))).astype(np.uint32) for key,bits in self.observations.items()}
        cfg = dict(self.cfg,draws=293)
        _,original = bootstrap(cfg,self.ids,labels)
        observed,_,_ = independent.draws(cfg,self.ids,self.observations)
        np.testing.assert_array_equal(original,observed)

    def test_reclassify_devices_after_sampling_families(self):
        from tools.pooled_stability import evaluate,tests,replicate,report
        # Include two unequal programs and a structural tie. Repeat each
        # sampled device explicitly to check the grouped family counts.
        rng = np.random.default_rng(71235)
        bank = rng.integers(0,51,size=(6,4,24))
        a = np.array([0,5,7])
        b = np.array([9,20,7])
        count = rng.multinomial(43,[.1,.3,.6],size=6)
        original = np.array([1,-1,0])
        stats = evaluate(bank,count,a,b,original)
        for j,(draw,repeats) in enumerate(zip(bank,count,strict=True)):
            diff = np.repeat(draw[:,a]-draw[:,b],repeats,axis=1)
            rank = np.sign(diff.sum(0))
            self.assertEqual(stats[j].tolist(),[(rank>0).sum(),(rank<0).sum(),diff.sum(),
                              min(diff.sum(1)),(rank!=np.repeat(original,repeats)).sum()])
        w = np.array([0,0,85,80,80,1000])
        l = np.array([0,1000,15,20,21,0])
        rules = tests(w,l,np.array([1,1,1,1,0,1]),1000)
        self.assertEqual(rules["share"].tolist(),[False,False,True,True,False,True])
        self.assertEqual(rules["win_lower"].tolist(),[False,False,True,True,True,True])
        self.assertFalse(rules["loss_upper"][1])
        self.assertFalse(rules["family"][4])
        sampled = replicate(self.cfg,self.ids,self.observations,chunk=83)
        data = report(self.cfg,sampled,audit.read(DEV/"results.json"))
        self.assertEqual(len(data["conditions"]),64)
        self.assertEqual(len(data["groups"]),12)
        for g in data["groups"]:
            self.assertEqual(sum(g["histogram"]),self.cfg["draws"])
            self.assertEqual(g["all_five"],g["histogram"][-1])
            self.assertLessEqual(g["all_five"],g["all_families_positive"])

    def test_first_example_preserves_each_joint_count(self):
        from tools.pooled_examples import partitions,examples
        from base64 import b64decode
        on,off = audit.PAIRS[0]
        old,new = self.observations[off],self.observations[on]
        rows,first = partitions(old.astype(bool),new.astype(bool))
        self.assertEqual(len(rows),576)
        for x,y in ((0,0),(0,23),(23,0),(16,4),(13,19)):
            states = 3*(old[:,x]+new[:,x])+old[:,y]+new[:,y]
            for k,(n,i) in enumerate(rows[24*x+y]):
                hits = np.flatnonzero(states==k)
                self.assertEqual(n,len(hits))
                self.assertEqual(i,int(hits[0]) if n else None)
                if n:
                    self.assertIn(i,first)
        pairs = examples(DEV,off,on,first,len(old))
        self.assertEqual(len(pairs),len(first))
        for words in pairs.values():
            self.assertEqual(len(words),2)
            self.assertTrue(all(b64decode(w).count(bytes([12]))==3 for w in words))
        altered = new.copy()
        altered[0,0] = 2
        with self.assertRaises(ValueError):
            partitions(old,altered)
        old2 = old.copy()
        old2[0,0] = 0
        with self.assertRaises(ValueError):
            partitions(old2,new)

    def test_independent_inference_and_jobs(self):
        record = independent.analysis(DEV,self.cfg,self.ids)
        self.assertEqual(record["comparisons"],256)
        self.assertEqual(record["decisions"],audit.read(DEV/"decisions.json"))
        checks = independent.jobs(DEV,self.cfg,True)
        self.assertEqual(checks["history"]["fresh_distinct"],44*512)
        self.assertEqual(checks["matched"],4096)
        one,two = b"first",b"second"
        keys = np.frombuffer(sha256(one).digest(),"V32")
        self.assertEqual(independent.disjoint(keys,iter([two])),1)
        with self.assertRaises(ValueError):
            independent.disjoint(keys,iter([two,one]))

    def test_upper_tail_inverse_at_confirmation_scale(self):
        from scipy.special import betaincinv
        for w,n in ((0,65536),(65536,65536),(60532,65536),(5187,6554),(62000,65536),
                    (1,65536),(32768,65536),(376,512)):
            official = betaincinv(w,n-w+1,.05) if w else 0
            self.assertAlmostEqual(independent.lower(w,n),official,places=11)

    def test_paired_transition_and_invalid_margins(self):
        a = np.array([5,-8,0,0,1,1,12,4])
        b = np.array([3,4,-1,0,0,0,3,15])
        movement = report.transition_table(a,b)
        self.assertEqual(movement.tolist(),[[3,2,0],[0,1,1],[1,0,0]])
        with self.assertRaises(ValueError):
            report.transition_table(a,b[:-1])
        margins = dict(wins=5,ties=2,losses=1,gain=0.)
        with self.assertRaises(ValueError):
            report.verify_margins(dict(movement=movement.tolist(),without=0.,with_checks=0.),margins,margins)

    def test_published_report_regenerates_and_detects_edits(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            report.publish(DEV,folder,folder/"demo")
            report.publish(DEV,folder,folder/"demo",True)
            data = audit.read(folder/"effects.json")
            self.assertEqual(len(data["effects"]),80)
            self.assertTrue(all(abs(r["effect"]-(r["peer_penalty"]-r["buyer_penalty"]))<1e-13
                                for r in data["effects"]))
            (folder/"accuracy.csv").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                report.publish(DEV,folder,folder/"demo",True)


class SharedWorkload(unittest.TestCase):
    def test_checked_coverage_requires_original_loss(self):
        from tools.pooled_opportunity import joint_workloads
        reference = np.ones((4,2),np.int64)
        # A second tree wins for exactly one of four placements when checked.
        # It loses 10 points there without checks. At least 40% of the menus
        # must use the tree to change 10% of the devices.
        options = np.stack([reference,reference.copy()])
        options[1,0,:] = 2
        group = (47,options,dict(guarded=reference,local=reference))
        def raw(old):
            return [{c:dict(groups=100,complete=x if s in ("long","short") else y)
                     for s in audit.ORDER for c in audit.SUITES[s]}
                    for x,y in ((100,100),(50,50),(75,old))]
        reports = joint_workloads([group],raw(40))
        for mode in ("checked_guarded","checked_both"):
            self.assertEqual(reports[mode]["without_original_guarded"]["status"],"open")
            result = reports[mode]["with_original_means"]
            self.assertEqual(result["status"],"excluded")
            num,den = result["worst_original_gain_upper"]
            self.assertLess(num,0)
            self.assertAlmostEqual(num/den,-.01,places=6)
        conflict = reports["checked_both_original_local"]
        self.assertEqual(conflict["without_original_guarded"]["status"],"excluded")
        self.assertNotIn("worst_original_gain_upper",conflict["with_original_means"])
        for rec in joint_workloads([group],raw(60)).values():
            self.assertEqual(rec["with_original_means"]["status"],"open")
            self.assertNotIn("worst_original_gain_upper",rec["with_original_means"])


class Certificates(unittest.TestCase):
    def test_small_exact_envelope_and_moment_product(self):
        from fractions import Fraction
        from tools.pooled_certificates import rational_limits,integer_tail
        # One possible win in a hundred menus plus an option in every
        # remaining menu to win one placement while losing another.
        p = {((0,0),(1,0)):1,((0,0),(1,1)):99}
        coverage,share = rational_limits(p,100)
        self.assertEqual(coverage,Fraction(1,240))
        self.assertEqual(share,Fraction(41,80))
        # For 1,000 certain ties and tilt 2 the bound is 2^-60.
        self.assertEqual(integer_tail({((0,0),):1000},1000,Fraction(2)),18)
        with self.assertRaises(ValueError):
            integer_tail(p,99,Fraction(2))
        with self.assertRaises(ValueError):
            rational_limits({((1,0),):1},1)

    def test_check_both_checkpoint_maps_and_tampered_dual(self):
        from tools.pooled_certificates import (SCALE,ORDER,orientations,enumerate_plans,
                                               verify_multiplier)
        from tools.sentinel_frontier import ordering
        self.assertEqual(ORDER,ordering())
        plans = enumerate_plans((DEV/"tables.bin").read_bytes()[:476])
        group = [(i,None,None,None,None) for i in orientations((4,5,6,8))]
        for panel in ("pulse","blackout"):
            options = plans(group,panel)
            self.assertGreater(len(options),1)
            self.assertTrue(all(len(plan)==4 for plan in options))
            targets = min(options)
            pinned = [(t,a,b,0,0) for (t,*_),(a,b) in zip(group,targets,strict=True)]
            self.assertIn(targets,plans(pinned,panel))
            for alt in plans(pinned,panel):
                for row,saved in zip(alt,targets,strict=True):
                    self.assertTrue(all(new==0 or old!=0 for new,old in zip(row,saved,strict=True)))
        weights = {"guarded/double/2/share":SCALE}
        key, = weights
        record = dict(nonzero_weights=weights,lower=-12*SCALE,upper=-6*SCALE,
                      denominator=80*3*50*SCALE,status="excluded")
        blocks = [(3,[{key:-2},{key:-3}])]
        self.assertTrue(verify_multiplier(record,blocks,set(weights),50))
        for altered in (dict(upper=-5*SCALE),dict(status="open"),
                        dict(nonzero_weights={key:SCALE-1})):
            with self.assertRaises(ValueError):
                verify_multiplier(dict(record,**altered),blocks,set(weights),50)


class Compact(unittest.TestCase):
    def test_progress_ignores_scores_and_truncation(self):
        from tools.pooled_summary import progress
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"start.json").write_bytes((DEV/"start.json").read_bytes())
            (root/"answers").mkdir()
            for name in ("31001.bin.gz","junk.bin.gz","31257.bin.gz.tmp"):
                (root/"answers"/name).write_bytes(b"no data")
            (root/"results.json").write_bytes(b"not readable")
            record = progress(root)
            self.assertEqual(record["devices"],256)
            self.assertFalse(record["sealed"])
            self.assertFalse(record["bound"])
            self.assertEqual(record["extra_blocks"],1)

    def test_overlapping_outcomes_and_correlated_budgets(self):
        from tools.pooled_summary import summarize,lines,overlap,outcome_counts,SUITES
        cases = {(1,1):2,(1,0):3,(0,0):5,(1,-1):7,(0,-1):11,(-1,-1):13}
        self.assertEqual(outcome_counts(cases),dict(win_only=5,loss_only=24,all_tied=5,
                                                    mixed=7,won_every=2,lost_every=13))
        summary = summarize(DEV,with_overlap=True)
        self.assertEqual(len(summary["overlap"]),20)
        self.assertIn("Unique devices"," ".join(lines(summary,"local")))
        raw = (DEV/"ids.bin").read_bytes()
        ids = np.frombuffer(raw,dtype="u1").reshape(512,2,2,7)
        scores = json.loads(gzip.decompress((DEV/"scores.json.gz").read_bytes()))
        for record in summary["overlap"]:
            x,y = (audit.BUYERS.index(record[k]) for k in ("buyer","peer"))
            ss = ("long","short") if record["workload"]=="inspected" else ("double","single")
            gap = []
            for s in ss:
                totals = sum(np.array([a["complete"] for a in scores[c]]) for c in SUITES[s])
                gap.append(totals[ids[...,x]]-totals[ids[...,y]])
            matrix = np.stack(gap,axis=-1)
            def check(view,stats):
                lo = view.reshape(512,-1).min(axis=1)
                hi = view.reshape(512,-1).max(axis=1)
                self.assertEqual(stats,dict(all_tied=sum((lo==0)&(hi==0)),mixed=sum((lo<0)&(hi>0)),
                                            win_only=sum((lo>=0)&(hi>0)),loss_only=sum((lo<0)&(hi<=0)),
                                            won_every=sum(lo>0),lost_every=sum(hi<0)))
            check(matrix,record["all_eight"])
            for i,p in enumerate(("pulse","blackout")):
                check(matrix[:,i],record["panels"][p]["both_lengths"])
                for j,s in enumerate(ss):
                    check(matrix[:,i,:,j],record["panels"][p][s])
        summary["rows"][0]["wins"] += 1
        with self.assertRaisesRegex(ValueError,"overlap margin"):
            overlap(raw,scores,summary["rows"])

    def test_compact_coverage_and_receipt(self):
        from tools.pooled_summary import summarize,lines,check_gate
        rec = summarize(DEV)
        self.assertEqual(len(rec["rows"]),256)
        self.assertEqual(rec["checks"],audit.read(DEV/"decisions.json"))
        self.assertEqual(sum(r["peer"]=="guarded" and r["focal"] for r in rec["rows"]),16)
        self.assertIn("pooled"," ".join(lines(rec,"guarded","pooled")))
        with self.assertRaises(ValueError):
            summarize(DEV,"0"*64)
        row = audit.read(DEV/"results.json")["double"]["panels"]["pulse"]["1"]["contrasts"]["pooled-guarded"]
        row["gate"]["consistent"] = not row["gate"]["consistent"]
        with self.assertRaises(ValueError):
            check_gate(row,512)
