"""Check the offline handoff against the sealed campaign, including all model bytes."""
import base64
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from counterpoint.io import ROOT, digest
from tools.focus_export import export
from tools.focus_report import report
from counterpoint.export import decode
from challenge.domain import trace
from tools.publish_local_v4 import bundle


class FocusBundle(unittest.TestCase):
    run_path = ROOT/"runs/v4"

    def test_bundles_reconstruct(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            bundle(self.run_path,out)
            for file in ("focus-models.js","focus-data.js"):
                self.assertEqual(digest(out/file),digest(ROOT/"demo"/file))
            js = (out/"focus-models.js").read_text(encoding="utf-8")
            lab = json.loads(js.split("=",1)[1].strip().rstrip(";"))
            tables = [base64.b64decode(x,validate=True) for x in lab["tables"]]
            self.assertEqual(tables[lab["reference"]],(self.run_path/"reference.cpt").read_bytes())
            self.assertEqual(lab["receipt"],digest(self.run_path/"receipt.json"))
            examples = {"recovery":"matched-win", "masked":"targeted-win", "relay":"weighted-comparison"}
            for cell,name in examples.items():
                saved = json.loads((ROOT/"examples/v4"/name/"pair.json").read_bytes())
                self.assertEqual(lab["archived"][cell],saved)
            for seed,models in lab["models"].items():
                raw = b"".join(tables[models[str(b)][a]] for b in lab["budgets"] for a in lab["arms"])
                self.assertEqual(raw,(self.run_path/seed/"models.bin").read_bytes())

    def test_paid_case_export(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            args = (self.run_path,out,20003,1,"matched","recovery",1,"loss")
            data = export(*args)
            self.assertEqual(data["receipt"],digest(self.run_path/"receipt.json"))
            self.assertEqual(data["format"],"counterpoint.live.v4")
            errors = {}
            for arm in ("targeted","matched"):
                raw = (out/(arm+".cpt")).read_bytes()
                self.assertEqual(list(raw),data["tables"][arm])
                table = decode(raw)
                errors[arm] = []
                for word in data["words"]:
                    state = 0
                    for i,(x,answer) in enumerate(zip(word,trace(word))):
                        state,y = table[state][x]
                        if y != answer:
                            errors[arm].append(i)
            self.assertEqual(errors["matched"],[])
            self.assertEqual(min(errors["targeted"]),data["tick"])
            with (out/"questions.csv").open(encoding="utf-8",newline="") as source:
                rows = list(csv.DictReader(source))
            self.assertEqual(len(rows),310)
            self.assertEqual(sum(r["phase"]=="replay" for r in rows),4)
            with self.assertRaises(ValueError):
                export(*args)

    def test_portable_scores(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            report(self.run_path,out)
            for name in ("curve.csv","comparisons.csv","witnesses.csv"):
                self.assertEqual(digest(out/name),digest(ROOT/"docs/v4"/name))

    def test_no_campaign_writes(self):
        out = self.run_path/"bad"
        with self.assertRaises(ValueError):
            export(self.run_path,out,20001,4,"weighted","relay",1)
        for func in (bundle, report):
            with self.assertRaises(ValueError):
                func(self.run_path,out)


if __name__ == "__main__":
    unittest.main()
