"""Regression checks for the V6 dashboard, audit exports and live replay."""
import base64
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from challenge.domain import EVENTS, trace
from challenge.learn import probe_word
from counterpoint.export import decode
from counterpoint.io import ROOT, digest, read, unpack
from tools.horizon_export import export, marked
from tools.publish_local_v6 import bundle


class QuestionAudit(unittest.TestCase):
    def test_bracket_only_device(self):
        bindings = list(range(9))
        bindings[4],bindings[6] = bindings[6],bindings[4]
        word = probe_word((9,4),2)
        self.assertEqual(marked(word,(9,4,2),bindings),
                         ("ARM [ARM] SET_A0 FLIP_A QUERY_A",2,"SWAP"))
        with self.assertRaises(ValueError):
            marked(word,(9,6,2),bindings)

    def test_ambiguous_suffix(self):
        word = probe_word((1,7),0)
        self.assertEqual(tuple(word),(0,7,9))
        self.assertEqual(marked(word,(1,7,0),list(range(9)))[1],2)

    def test_preserve_seal(self):
        root = ROOT/"runs/v6"
        with self.assertRaises(ValueError):
            bundle(root,root/"invalid")
        with self.assertRaises(ValueError):
            export(root,root/"invalid","calibration",40001,1,"entropy","primary")


@unittest.skipUnless((ROOT/"demo/horizon-models.js").exists(),"requires the V6 viewer bundle")
class HorizonBundle(unittest.TestCase):
    run_path = ROOT/"runs/v6"

    def test_reconstruction(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            bundle(self.run_path,out)
            for name in ("horizon-data.js","horizon-models.js"):
                self.assertEqual(digest(out/name),digest(ROOT/"demo"/name))
            lab = json.loads((out/"horizon-models.js").read_text(encoding="utf-8")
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
                    self.assertEqual(row["format"],"counterpoint.live.v6")
                    self.assertEqual(row["peer"],"entropy")
                    self.assertNotIn("tables",row)

    def test_export_charges_and_bindings(self):
        config = read(self.run_path/"start.json")["config"]
        seed = config["seeds"][0]
        logs = unpack(self.run_path/str(seed)/"labels.json.gz")
        with TemporaryDirectory() as tmp:
            for panel in ("cold","shuffled","calibration"):
                out = Path(tmp)/panel
                payload = export(self.run_path,out,panel,seed,2,"entropy","primary")
                self.assertEqual(payload,read(out/"pair.json"))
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
                    words = row["annotated_input"].split()
                    j = int(row["device_tick"])-1
                    self.assertEqual(words[j],"["+row["input"].split()[j]+"]")
                    e = EVENTS.index(words[j][1:-1])
                    self.assertEqual(row["canonical_binding"],EVENTS[logs[panel]["bindings"][e]])
                errors = []
                for arm in ("targeted","entropy"):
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
