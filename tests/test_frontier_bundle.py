"""Check the offline handoff against the sealed campaign, including all model bytes."""
import base64
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from counterpoint.io import ROOT, digest
from tools.frontier_export import export
from tools.publish_local_v3 import bundle


class FrontierBundle(unittest.TestCase):
    run_path = ROOT/"runs/v3"

    def test_bundles_reconstruct(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            bundle(self.run_path,out)
            for file in ("frontier-models.js","frontier-data.js"):
                self.assertEqual(digest(out/file),digest(ROOT/"demo"/file))
            js = (out/"frontier-models.js").read_text(encoding="utf-8")
            lab = json.loads(js.split("=",1)[1].strip().rstrip(";"))
            tables = [base64.b64decode(x,validate=True) for x in lab["tables"]]
            self.assertEqual(tables[lab["reference"]],(self.run_path/"reference.cpt").read_bytes())
            self.assertEqual(lab["receipt"],digest(self.run_path/"receipt.json"))
            for seed,models in lab["models"].items():
                raw = b"".join(tables[models[str(b)][a]] for b in lab["budgets"] for a in lab["arms"])
                self.assertEqual(raw,(self.run_path/seed/"models.bin").read_bytes())

    def test_paid_input_and_failure(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            args = (self.run_path,out,10082,16,"weighted","cascade",1)
            data = export(*args)
            self.assertEqual(data["number"],10241)
            self.assertEqual(data["receipt"],digest(self.run_path/"receipt.json"))
            for arm in ["targeted","weighted"]:
                self.assertEqual(list((out/(arm+".cpt")).read_bytes()),data["tables"][arm])
            with (out/"questions.csv").open(encoding="utf-8",newline="") as source:
                rows = list(csv.DictReader(source))
            self.assertEqual(len(rows),370)
            self.assertEqual(sum(r["phase"]=="replay" for r in rows),64)
            with self.assertRaises(ValueError):
                export(*args)

    def test_no_campaign_writes(self):
        with self.assertRaises(ValueError):
            export(self.run_path,self.run_path/"bad",10001,16,"predictive","chain",1)
        with self.assertRaises(ValueError):
            bundle(self.run_path,self.run_path/"bad")


if __name__ == "__main__":
    unittest.main()
