"""Re-open individual matched pairs without loading any acquisition code."""
from contextlib import redirect_stderr
import csv
import gzip
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tools.pooled_case import (BUYERS,CELLS,PEERS,ROOT,RUN,digest,extract,main,persist,
                               read_case,trials)

DEV = ROOT/"runs/pooled-dev"
SAMPLE = (31001,"pulse",1,"targeted","guarded","parcel",1)


class PairedCase(TestCase):
    def test_pilot_edges_and_purchase_prefixes(self):
        options = tuple(a for a in BUYERS if a not in PEERS)
        for i,(family,other) in enumerate(CELLS.items()):
            for seed,number,panel,peer in ((31001,1,"pulse","guarded"),(31512,512,"blackout","local")):
                with self.subTest(family=family,seed=seed):
                    buyer = options[i%len(options)]
                    previous = None
                    for budget in (1,2):
                        data = extract(DEV,seed,panel,budget,buyer,peer,family,number)
                        p = json.loads(data["record.json"])
                        self.assertEqual(p["mode"],"development")
                        self.assertEqual(len(json.loads(data["setup.json"])),72)
                        self.assertEqual(p["checked"],other)
                        self.assertEqual(p["sha256"],{k:digest(v) for k,v in data.items() if k!="record.json"})
                        for arm in (buyer,peer):
                            purchases = p["buyers"][arm]["paid"]
                            self.assertEqual(len(purchases),2*budget)
                            for question in purchases:
                                self.assertEqual([p["events"][j] for j in question["physical"]],question["word"])
                            if previous:
                                self.assertEqual(purchases[:2],previous[arm]["paid"])
                        previous = p["buyers"]
                        ticks = 0
                        for version,cell in (("original",family),("inspected",other)):
                            expected = json.loads(gzip.decompress((DEV/f"inputs/{cell}.json.gz").read_bytes()))
                            live = json.loads(data[version+".json"])
                            self.assertEqual(live["words"],expected[number-1]["words"])
                            self.assertEqual(live["tick"]+1,p["versions"][version]["open_at"])
                            self.assertEqual(bytes(live["tables"]["targeted"]),data[buyer+".cpt"])
                            self.assertEqual(bytes(live["tables"][peer]),data[peer+".cpt"])
                            ticks += sum(map(len,live["words"]))
                        self.assertEqual(len(list(csv.DictReader(StringIO(data["steps.csv"].decode())))),ticks)

    def test_exported_confirmations(self):
        for sample,expected in (
                ((801005,"pulse",2,"targeted","guarded","parcel",129),[130,130]),
                ((866536,"blackout",1,"pooled","local","phantom",32768),[9,9])):
            with self.subTest(seed=sample[0]):
                folder = ROOT/"examples/v11/paired"/f"{sample[-2]}-{sample[-1]}"
                archived = extract(RUN,*sample,pin=digest((RUN/"receipt.json").read_bytes()))
                persist(archived,folder,verify=True)
                doc = json.loads(archived["record.json"])
                self.assertEqual(doc["versions"]["inspected"]["first_errors"][sample[4]],expected)

    def test_reject_invalid_settings(self):
        for i,x in enumerate((31000,"test",3,"local","pooled","dispatch",0)):
            with self.subTest(index=i), self.assertRaisesRegex(ValueError,"invalid seed"):
                extract(DEV,*SAMPLE[:i],x,*SAMPLE[i+1:])
        for i,x in ((0,31513),(2,True),(6,513)):
            with self.assertRaisesRegex(ValueError,"invalid seed"):
                extract(DEV,*SAMPLE[:i],x,*SAMPLE[i+1:])
        with self.assertRaisesRegex(ValueError,"digest mismatch"):
            extract(DEV,*SAMPLE,pin="0"*64)
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            main("--seed 31001 --panel pulse --budget 2 --family parcel --pair 1 --verify".split())

    def test_incorrect_deployment_or_member_fails(self):
        block = gzip.decompress((DEV/"answers/31001.bin.gz").read_bytes())
        ids = bytearray((DEV/"ids.bin").read_bytes())
        ids[BUYERS.index("targeted")] ^= 1
        with self.assertRaisesRegex(ValueError,"deployment"):
            trials(block,ids,0,0,1,("targeted",))
        with self.assertRaisesRegex(ValueError,"incorrect pair"):
            read_case((DEV/"inputs/parcel.json.gz").read_bytes(),"other",3)
        with TemporaryDirectory() as tmp:
            broken = Path(tmp)
            (broken/"receipt.json").write_bytes((DEV/"receipt.json").read_bytes())
            (broken/"start.json").write_text("{}")
            with self.assertRaisesRegex(ValueError,"unmatched start"):
                extract(broken,*SAMPLE)

    def test_no_clobber_or_extra_files(self):
        data = extract(DEV,*SAMPLE)
        with self.assertRaisesRegex(ValueError,"in a study"):
            persist(data,DEV/"not-allowed")
        with TemporaryDirectory() as tmp:
            target = Path(tmp)/"export"
            persist(data,target)
            persist(data,target,True)
            with self.assertRaisesRegex(ValueError,"new folder"):
                persist(data,target)
            (target/"junk").touch()
            with self.assertRaisesRegex(ValueError,"wrong file set"):
                persist(data,target,True)
            (target/"junk").unlink()
            (target/"steps.csv").write_bytes(b"")
            with self.assertRaisesRegex(ValueError,"different export"):
                persist(data,target,True)
            self.assertEqual((target/"steps.csv").read_bytes(),b"")
