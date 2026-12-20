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
