"""Regression checks for the V10 dashboard, audit exports and live replay."""
import base64
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from challenge.domain import ACTIONS, EVENTS, trace
from counterpoint.export import decode
from counterpoint.io import ROOT, digest, read, unpack
from tools.balance_export import export, offers, Cases, marked, write_files
from balance.replay import COMMON, windows
from tools.publish_local_v10 import bundle


class QuestionAudit(unittest.TestCase):
    def test_preserve_seal(self):
        root = ROOT/"runs/v10"
        with self.assertRaises(ValueError):
            bundle(root,root/"invalid")
        with self.assertRaises(ValueError):
            export(root,root/"invalid","scan",90001,1,"local","primary")


@unittest.skipUnless((ROOT/"demo/balance-models.js").exists(),"requires the V10 viewer bundle")
class BalanceBundle(unittest.TestCase):
    run_path = ROOT/"runs/v10"

    def test_registry(self):
        report = json.loads((ROOT/"demo/balance-data.js").read_text(encoding="utf-8")
                            .split("=",1)[1].strip().rstrip(";"))
        self.assertEqual(report["practice"],read(self.run_path/"practice.json"))
        for suite,prefix in (("panels",""),("replication","replication-")):
            decisions = read(self.run_path/(prefix+"decision.json"))
            for panel,entry in report[suite].items():
                self.assertEqual(decisions[panel],entry["decision"])
        trajectories = report["trajectories"]
        self.assertEqual(list(report["panels"]),list(COMMON))
        self.assertLessEqual(len(trajectories),sum(len(v["seeds"])*len(v["arms"])
                            for v in report["panels"].values()))
        # Decode representative paths directly against the charged transcripts.
        for panel,data in report["panels"].items():
            for s in (data["seeds"][0],data["seeds"][-1]):
                log = unpack(self.run_path/str(s)/"labels.json.gz")[panel]
                sizes = offers(panel,s,log["arms"])
                for a,arm in log["arms"].items():
                    path,counts = trajectories[data["traces"][str(s)][a]]
                    self.assertEqual(counts,arm["remaining"])
                    self.assertEqual(len(path)+1,len(counts))
                    self.assertEqual(report["menus"][data["choices"][str(s)][a]],sizes[a])
                    for i,((word,y),coord) in enumerate(zip(arm["labels"],arm["order"],strict=True)):
                        text = marked(word,coord,log["bindings"])[0]
                        self.assertEqual(report["vocabulary"][path[i]],[text,ACTIONS[y]])

    def test_reconstruction(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            bundle(self.run_path,out)
            for name in ("balance-data.js","balance-models.js"):
                self.assertEqual(digest(out/name),digest(ROOT/"demo"/name))
            lab = json.loads((out/"balance-models.js").read_text(encoding="utf-8")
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
                    long = row["number"]>30*8192
                    for w in row["words"]:
                        self.assertTrue(241<=len(w)<=255 if long else 120<=len(w)<=127)
                        self.assertEqual(w.count(12),int(long))
                    self.assertEqual(row["panel"],panel)
                    self.assertEqual(row["receipt"],data["receipt"])
                    self.assertEqual(row["format"],"counterpoint.live.v10")
                    self.assertEqual(row["peer"],"local")
                    self.assertNotIn("tables",row)

    def test_export_charges_and_bindings(self):
        config = read(self.run_path/"start.json")["config"]
        seed = config["seeds"][0]
        logs = unpack(self.run_path/str(seed)/"labels.json.gz")
        with TemporaryDirectory() as tmp:
            cases = Cases(self.run_path)
            cases.load(i for panel in COMMON for i in cases.ids(panel,seed,2,"local"))
            for panel in COMMON:
                out = Path(tmp)/panel
                payload = cases.pair(panel,seed,2,"local",cases.bounds("primary")[0])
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
                        self.assertTrue(all(not row[k] for k in ("state","command","probe_index")))
                        continue
                    if row["phase"]=="replay":
                        k = i-len(logs[panel]["common"])-1
                        order = logs[panel]["arms"][row["method"]]["order"]
                        self.assertEqual((int(row["state"]),EVENTS.index(row["command"]),int(row["probe_index"])),
                                         tuple(order[k]))
                        self.assertIn(tuple(order[k]),choices[k])
                        used = order[:k]
                        self.assertEqual(int(row["eligible_questions"]),len(set(choices[k])-set(map(tuple,used))))
                    words = row["annotated_input"].split()
                    j = int(row["device_tick"])-1
                    self.assertEqual(words[j],"["+row["input"].split()[j]+"]")
                    e = EVENTS.index(words[j][1:-1])
                    self.assertEqual(row["canonical_binding"],EVENTS[logs[panel]["bindings"][e]])
                errors = []
                for arm in ("targeted","local"):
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
