"""Check the V5 delivery against the sealed archives."""
import base64
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from challenge.domain import trace
from counterpoint.io import ROOT, read, digest
from counterpoint.export import decode
from tools.pinpoint_export import export
from tools.pinpoint_report import report
from tools.publish_local_v5 import bundle


class PinpointBundle(unittest.TestCase):
    run_path = ROOT/"runs/v5"

    def test_reconstruction(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            bundle(self.run_path,out)
            for name in ("pinpoint-data.js","pinpoint-models.js"):
                self.assertEqual(digest(out/name),digest(ROOT/"demo"/name))
            lab = json.loads((out/"pinpoint-models.js").read_text(encoding="utf-8")
                             .split("=",1)[1].strip().rstrip(";"))
            tables = (self.run_path/"tables.bin").read_bytes()
            models = read(self.run_path/"ids.json")
            for panel,data in lab.items():
                self.assertEqual(panel,data["panel"])
                self.assertEqual(data["receipt"],digest(self.run_path/"receipt.json"))
                self.assertEqual(models[panel],data["models"])
                raw = [base64.b64decode(entry,validate=True) for entry in data["tables"]]
                self.assertEqual(raw.pop(data["reference"]),(self.run_path/"reference.cpt").read_bytes())
                self.assertEqual(b"".join(raw),tables)
                for row in data["archived"].values():
                    self.assertEqual(row["panel"],panel)
                    self.assertEqual(row["receipt"],data["receipt"])
                    for arm in ("targeted","matched"):
                        idx = models[panel][row["seed"]][row["budget"]][arm]
                        self.assertEqual(bytes(row["tables"][arm]),raw[idx])
            for name,panel,key in (("standard-win","standard","burst-30002-1-win"),
                                   ("lean-win","lean","braid-30002-1-win"),
                                   ("lean-loss","lean","braid-30002-1-loss")):
                self.assertEqual(read(ROOT/"examples/v5"/name/"pair.json"),lab[panel]["archived"][key])

    def test_roundtrip_and_lean_cost(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            payload = export(self.run_path,out,"lean",30002,1,"matched","primary",find="loss")
            self.assertEqual(payload,read(ROOT/"examples/v5/lean-loss/pair.json"))
            with (out/"questions.csv").open(encoding="utf-8",newline="") as src:
                rows = list(csv.DictReader(src))
            self.assertEqual(len(rows),202)
            self.assertEqual(sum(row["phase"]=="replay" for row in rows),4)
            errors = {}
            for arm in ("targeted","matched"):
                table = decode((out/(arm+".cpt")).read_bytes())
                errors[arm] = []
                for word in payload["words"]:
                    state = 0
                    for i,(x,y) in enumerate(zip(word,trace(word))):
                        state,label = table[state][x]
                        if y!=label:
                            errors[arm].append(i)
            self.assertEqual(errors["matched"],[])
            self.assertEqual(min(errors["targeted"]),payload["tick"])

    def test_csv_reconstruction(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            report(self.run_path,out)
            for name in ("curve.csv","comparisons.csv","witnesses.csv","matched.csv"):
                self.assertEqual(digest(out/name),digest(ROOT/"docs/v5"/name))

    def test_preserve_seal(self):
        bad = self.run_path/"invalid"
        for action in (bundle,report):
            with self.assertRaises(ValueError):
                action(self.run_path,bad)
        with self.assertRaises(ValueError):
            export(self.run_path,bad,"standard",30001,1,"matched","primary")
