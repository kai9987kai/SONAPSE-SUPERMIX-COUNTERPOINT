"""Regression checks for the V8 dashboard, audit exports and live replay."""
import base64
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from challenge.domain import EVENTS, trace
from counterpoint.export import decode
from counterpoint.io import ROOT, digest, read, unpack
from tools.apex_export import export, offers, Cases, write_files
from apex.replay import COMMON, windows
from tools.publish_local_v8 import Leaders, bundle


class QuestionAudit(unittest.TestCase):
    def test_window_sizes(self):
        for panel in COMMON:
            choices = windows(-201,panel)
            selected,counts = [],[]
            for group in choices:
                eligible = [q for q in group if q not in selected]
                counts.append(len(eligible))
                selected.append(eligible[0])
            record = {"peer":{"order":selected}}
            self.assertEqual(offers(panel,-201,record)["peer"],counts)
            selected[1] = selected[0]
            with self.assertRaises(ValueError):
                offers(panel,-201,record)
        record = {"peer":{"order":[group[0] for group in windows(-201,"scan")]}}
        record["peer"]["order"][1] = (0,4,1)
        with self.assertRaises(ValueError):
            offers("scan",-201,record)

    def test_drawing_categories(self):
        leaders = Leaders()
        ports = [4,5,6,8]
        self.assertEqual(leaders.supported("scan",[]).bit_count(),24)
        with self.assertRaises(ValueError):
            leaders.supported("ring",[])
        self.assertEqual(leaders.supported("ring",ports),leaders.supported("stress",ports))
        masks = {leaders.supported(panel,ports) for panel in ("ring","tile","paired")}
        self.assertEqual(len(masks),3)
        for mask in masks:
            self.assertEqual(mask.bit_count(),4)
            self.assertTrue(mask & (1<<leaders.order.index(tuple(ports))))

    def test_preserve_seal(self):
        root = ROOT/"runs/v8"
        with self.assertRaises(ValueError):
            bundle(root,root/"invalid")
        with self.assertRaises(ValueError):
            export(root,root/"invalid","scan",60001,1,"myopic","primary")


@unittest.skipUnless((ROOT/"demo/apex-models.js").exists(),"requires the V8 viewer bundle")
class ApexBundle(unittest.TestCase):
    run_path = ROOT/"runs/v8"

    def test_reconstruction(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            bundle(self.run_path,out)
            for name in ("apex-data.js","apex-models.js"):
                self.assertEqual(digest(out/name),digest(ROOT/"demo"/name))
            lab = json.loads((out/"apex-models.js").read_text(encoding="utf-8")
                             .split("=",1)[1].strip().rstrip(";"))
            models = read(self.run_path/"ids.json")
            raw = [base64.b64decode(entry,validate=True) for entry in lab["tables"]]
            self.assertEqual(raw.pop(),(self.run_path/"reference.cpt").read_bytes())
            self.assertEqual(b"".join(raw),(self.run_path/"tables.bin").read_bytes())
            self.assertEqual(list(models),list(lab["panels"]))
            for panel,data in lab["panels"].items():
                self.assertEqual(data["reference"],len(raw))
                self.assertEqual(panel,data["panel"])
                self.assertEqual(data["receipt"],digest(self.run_path/"receipt.json"))
                self.assertEqual(models[panel],data["models"])
                for row in data["archived"].values():
                    self.assertEqual(row["panel"],panel)
                    self.assertEqual(row["receipt"],data["receipt"])
                    self.assertEqual(row["format"],"counterpoint.live.v8")
                    self.assertEqual(row["peer"],"myopic")
                    self.assertNotIn("tables",row)

    def test_export_charges_and_bindings(self):
        config = read(self.run_path/"start.json")["config"]
        seed = config["seeds"][0]
        logs = unpack(self.run_path/str(seed)/"labels.json.gz")
        with TemporaryDirectory() as tmp:
            cases = Cases(self.run_path)
            cases.load(i for panel in COMMON for i in cases.ids(panel,seed,2,"myopic"))
            for panel in COMMON:
                out = Path(tmp)/panel
                payload = cases.pair(panel,seed,2,"myopic",cases.bounds("primary")[0])
                write_files(out,payload,logs[panel])
                choices = windows(seed,panel)
                self.assertEqual(payload,read(out/"pair.json"))
                self.assertEqual(read(out/"layout.json"),dict(
                    panel=panel,seed=str(seed),public_port_order=[EVENTS[i] for i in logs[panel]["layout"]]))
                with (out/"questions.csv").open(encoding="utf-8",newline="") as src:
                    rows = list(csv.DictReader(src))
                self.assertEqual(len(rows),2*(config["panels"][panel]["common"]+4))
                self.assertEqual(sum(row["phase"]=="replay" for row in rows),8)
                for row in rows:
                    i = int(row["label_call"])
                    if i<=72:
                        self.assertEqual(row["device_tick"],"")
                        self.assertEqual(row["annotated_input"],row["input"])
                        continue
                    if row["phase"]=="replay":
                        k = i-len(logs[panel]["common"])-1
                        used = logs[panel]["arms"][row["method"]]["order"][:k]
                        self.assertEqual(int(row["eligible_questions"]),len(set(choices[k])-set(map(tuple,used))))
                    words = row["annotated_input"].split()
                    j = int(row["device_tick"])-1
                    self.assertEqual(words[j],"["+row["input"].split()[j]+"]")
                    e = EVENTS.index(words[j][1:-1])
                    self.assertEqual(row["canonical_binding"],EVENTS[logs[panel]["bindings"][e]])
                errors = []
                for arm in ("targeted","myopic"):
                    raw = (out/(arm+".cpt")).read_bytes()
                    self.assertEqual(bytes(payload["tables"][arm]),raw)
                    table = decode(raw)
                    for word in payload["words"]:
                        state = 0
                        for i,(event,y) in enumerate(zip(word,trace(word))):
                            state,label = table[state][event]
                            if y!=label:
                                errors.append(i)
                                break
                self.assertEqual(payload["tick"],min(errors,default=len(payload["words"][0])-1))
