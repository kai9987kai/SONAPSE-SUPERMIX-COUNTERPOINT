"""Compatibility, field reader, independent replay and analytical bound checks."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from counterpoint.export import encode
from counterpoint.io import ROOT,unpack
from challenge.learn import probe_word
from sentinel.training import answer,bindings
from sentinel import replay
import targeted_replay
from prepared_sentinel import Plan,prepare,WORKLOADS
from tools.check_sentinel_plans import SAMPLE
from tools.sentinel_limit import envelope,Bound
from tools.sentinel_mounts import worker,public,deck,window,simulate
from tools.native_sentinel import direct
from tools.audit_sentinel import registration,inference
from tools.parity import reference,cells

HASH = "daedb7bd159a9debea55822a108f30c11418a79e59803e14ac5b343283423f62"
DEV = ROOT/"runs/v11-dev"


def open_plan(mode="inspected",data=None):
    return Plan(data or SAMPLE.read_bytes(),sha256(data).hexdigest() if data else HASH,27058,
                "pulse",trusted_layout=True,workload=mode)


class Reader(unittest.TestCase):
    def test_shared_anchors_and_no_unpaid_answers(self):
        reads = []
        def anchor(word):
            reads.append(word)
            return answer(word)
        raw = prepare(anchor,27058,"pulse",trusted_layout=True)
        self.assertEqual(len(reads),72)
        self.assertEqual(raw,SAMPLE.read_bytes())
        key = bindings(27058,"pulse")
        for mode,arm in WORKLOADS.items():
            plan = open_plan(mode)
            purchases = []
            def device(q):
                self.assertEqual(q,plan.step(purchases).coordinate)
                s,e,j = q
                y = answer(probe_word((s,key[e]),j))
                purchases.append(y)
                return y
            out,log = targeted_replay.fit(answer,device,27058,[1,2],"pulse",
                                           trusted_layout=True,workload=mode)
            self.assertEqual(len(purchases),4)
            self.assertEqual(log["registered_arms"],{"targeted":arm})
            self.assertEqual(log["arms"]["targeted"]["order"][:4],
                unpack(DEV/"seeds/27058.json.gz")["logs"]["pulse"]["arms"][arm]["order"][:4])
            for i in (1,2):
                self.assertEqual(plan.step(purchases[:i*2]).cpt1,encode(out[i]["targeted"]))
        self.assertNotEqual(open_plan().step([1]).coordinate,open_plan("standard").step([1]).coordinate)

    def test_bad_contract_before_any_device_read(self):
        for flag in [dict(trusted_layout=False),dict(trusted_layout=True,guarded_edits=True),
                     dict(trusted_layout=True,balanced=True)]:
            with self.assertRaises(ValueError):
                targeted_replay.fit(self.fail,self.fail,27058,[1],"pulse",workload="inspected",**flag)
        for panel,mode in (("pulse","fake"),("stress","standard"),("cold","inspected")):
            with self.assertRaises(ValueError):
                targeted_replay.fit(self.fail,self.fail,27058,[1],panel,trusted_layout=True,workload=mode)
        with self.assertRaises(ValueError):
            targeted_replay.fit(lambda w:1,self.fail,27058,[1],"pulse",
                                trusted_layout=True,workload="standard")
        with self.assertRaises(ValueError):
            prepare(self.fail,27058,"pulse")
        with self.assertRaises(ValueError):
            Plan(SAMPLE.read_bytes(),HASH,27058,"pulse",trusted_layout=False,workload="inspected")

    def test_bad_nodes_and_unreachable_answers(self):
        sample = json.loads(SAMPLE.read_bytes())
        for key,value in (("seed",15),("format","v10"),("setup",[1]*72)):
            with self.assertRaises(ValueError):
                open_plan(data=json.dumps(dict(sample,**{key:value})).encode())
        data = deepcopy(sample)
        data["paths"]["inspected"]["1"][0] = [0,6,1]
        with self.assertRaises(ValueError):
            open_plan(data=json.dumps(data).encode())
        for path in ((True,),(1,1,3,2,3),(2,3,2,3),("1",)):
            with self.assertRaises(ValueError):
                open_plan().step(path)

    def test_read_without_site_packages_and_exclusive_export(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"table.cpt"
            def run(seq):
                return subprocess.run([sys.executable,"-B","-S","-m","prepared_sentinel",str(SAMPLE),
                    "--sha256",HASH,"--seed","27058","--panel","pulse","--trusted-layout",
                    "--workload","inspected","--answers",seq,"--out",str(path)],
                    cwd=ROOT,capture_output=True,text=True)
            self.assertNotEqual(run("1").returncode,0)
            self.assertFalse(path.exists())
            one = run("11")
            self.assertEqual(one.returncode,0,one.stderr)
            self.assertEqual(path.read_bytes(),open_plan().step((1,1)).cpt1)
            self.assertNotEqual(run("1132").returncode,0)


class Independent(unittest.TestCase):
    def test_predictor_and_ledger_tamper(self):
        p,physical = worker()
        row = unpack(DEV/"seeds/27058.json.gz")
        for panel in ("pulse","outage","eclipse","stress","fixture"):
            log,costs = row["logs"][panel],row["costs"][panel]
            result,_ = p.examine(27058,panel,log,costs)
            offset = list(row["logs"]).index(panel)*40
            self.assertEqual(result,bytes.fromhex(row["ids"])[offset:offset+40])
            broken = deepcopy(log)
            broken["arms"]["targeted"]["labels"][0][1] = 0
            with self.assertRaises(ValueError):
                p.examine(27058,panel,broken,costs)
        self.assertEqual(len(simulate(27058)),6*4*9)

    def test_population_bound(self):
        no_room = envelope({frozenset([(0,0),(1,1)]):97})
        self.assertEqual(no_room["maximum_net"],0)
        self.assertEqual(no_room["expected_changed_ceiling"],0)
        self.assertLess(no_room["independent_log10_bound"],0)
        simple = envelope({frozenset([(0,0),(1,0)]):100})
        self.assertEqual(simple["ratio"],[1,4])
        self.assertTrue(simple["population_can_meet_coverage"])
        self.assertEqual(simple["independent_log10_bound"],0)
        certain = envelope({frozenset([(0,0)]):10})
        self.assertFalse(certain["population_can_meet_coverage"])

    def test_bound_matches_brute_force_for_first_replay(self):
        model,physical = worker()
        for panel in ("pulse","blackout","duplex"):
            rows = tuple(physical[key] for key in public(27058,panel))
            slots = tuple(tuple(sorted(model.menu(m))) for m in window(panel,*deck(27058)))[:2]
            limit = Bound(model,physical).exact(rows,slots)
            support = sum(model.wirings[w] for w in public(27058,panel))
            brute = max(sum(max(sum(bool((subset & -subset) & support)
                               for subset in model.outcomes(group)[second]) for second in slots[1])
                            for group in model.outcomes(model.top)[first]) for first in slots[0])
            self.assertEqual(limit,brute)

    def test_native_detection_of_wrong_state_and_late_tick(self):
        table = (DEV/"tables.bin").read_bytes()[:476]
        feed = bytes([12]+[8]*257+[9])
        events = np.frombuffer(feed,np.uint8)
        raw = reference(cells(table),feed)
        labels = np.frombuffer(raw,np.uint8)[1::2].copy()
        starts,ends = np.array([1]),np.array([len(feed)])
        labels[-1] ^= 1
        records,missed = direct(table,raw,events,starts,ends,labels)
        self.assertEqual(int(records[0,1]),257)
        self.assertEqual(int(missed[0]),1)
        broken = bytearray(raw)
        broken[10] ^= 1
        with self.assertRaises(ValueError):
            direct(table,broken,events,starts,ends,labels)

    def test_second_implementation_all_pilot_intervals(self):
        cfg,ids,n = registration(DEV)
        self.assertGreater(n,256)
        verified = inference(DEV,cfg,ids)
        self.assertEqual(verified["comparisons"],2040)
        self.assertEqual(verified["intervals"],6120)


class ReleaseIntegrity(unittest.TestCase):
    def test_both_rate_checks_per_summary_including_null_results(self):
        from tools.check_sentinel_release import rate_inventory
        panels = json.loads((ROOT/"docs/pooled/rate-bound.json").read_bytes())["panels"]
        rows = [(panel,peer,r["known"]["through"],r["shared"]["through"],"")
                for panel,settings in panels.items() for peer,r in settings.items()]
        self.assertEqual(rate_inventory(rows,panels),8)
        self.assertIn(("blackout","guarded",None,None,""),rows)
        with self.assertRaisesRegex(ValueError,"missing"):
            rate_inventory(rows[1:],panels)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            rate_inventory(rows[:-1]+[rows[0]],panels)
        with self.assertRaisesRegex(ValueError,"different"):
            rate_inventory([("blackout","guarded",None,0,"")],panels)
        with self.assertRaisesRegex(ValueError,"unexpected"):
            rate_inventory([("other","guarded",None,None,"")],panels)

    def test_sealed_inventory_rejects_added_missing_and_changed_members(self):
        from tools.check_sentinel_release import check_archive
        with TemporaryDirectory() as parent:
            root = Path(parent)
            (root/"seeds").mkdir()
            key = "seeds/0001.gz"
            raw = b"frozen"
            (root/"receipt.json").write_text(json.dumps({"sha256":{key:sha256(raw).hexdigest()}}))
            with self.assertRaisesRegex(ValueError,"archive members"):
                check_archive(root)
            (root/key).write_bytes(raw)
            self.assertEqual(check_archive(root),1)
            (root/key).write_bytes(b"edited")
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                check_archive(root)
            (root/key).write_bytes(raw)
            (root/"seed-extra").write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"archive members"):
                check_archive(root)

    def test_reader_checks_run_without_site_packages(self):
        command = ("from tools.check_sentinel_release import ROOT,check_readers,read\n"
                   "check_readers(read(ROOT/'configs/freeze-v11.json')['development'])")
        subprocess.run([sys.executable,"-B","-S","-c",command],cwd=ROOT,check=True)
