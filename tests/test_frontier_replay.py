"""Check information budgets, legacy parity, strict consistency and sealed files."""
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from challenge import domain, learn
from counterpoint.io import index, read, save
from frontier import replay
from frontier.campaign import CONFIG, answer, assess, audit_log, check, model_bytes


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = read(CONFIG)
        cls.seed = 3007
        cls.programs,cls.log = replay.fit(answer,cls.seed,cls.cfg["budgets"])

    def test_v2_exact(self):
        old,ledger = learn.learn(answer,self.seed,self.cfg["budgets"])
        self.assertEqual(ledger["common"],self.log["common"])
        for name in replay.LEGACY:
            old_name = "targeted" if name == "previous" else name
            self.assertEqual(ledger["arms"][old_name]["labels"],self.log["arms"][name]["labels"])
            for b in old:
                self.assertEqual(old[b][old_name],self.programs[b][name])

    def test_information_and_size(self):
        costs = audit_log(self.log,self.seed,self.cfg)
        self.assertEqual(self.log["arms"]["prior"],self.log["arms"]["random"])
        for b in self.cfg["budgets"]:
            self.assertEqual({v["labels"] for v in costs[str(b)].values()}, {153+2*b})
        self.assertEqual(len(model_bytes(self.programs,self.cfg)),len(replay.ARMS)*4*476)
        self.assertEqual(len(self.log["arms"]["paired"]["order"]),32)
        self.assertEqual(len(self.log["arms"]["targeted"]["order"]),64)

    def test_transcript_rejects_forgery(self):
        for item in ("duplicated","wrong","truncated"):
            log = copy.deepcopy(self.log)
            arm = log["arms"]["targeted"]
            if item == "duplicated":
                arm["order"][0] = arm["order"][1]
            if item == "wrong":
                arm["labels"][0][1] = 0
            if item == "truncated":
                log["common"].pop()
            with self.assertRaises(ValueError):
                audit_log(log,self.seed,self.cfg)

    def test_nested_and_independent(self):
        tables,log = replay.fit(answer,self.seed,[4,8],["targeted"])
        self.assertEqual(tables[8]["targeted"],self.programs[8]["targeted"])
        for field in ("labels","order"):
            self.assertEqual(log["arms"]["targeted"][field],self.log["arms"]["targeted"][field][:16])
        self.assertEqual(tables[4]["targeted"],self.programs[4]["targeted"])

    def test_score_matches_weighted_elimination(self):
        sig = tuple(tuple(domain.trace(p+q)[-1] for q in learn.PROBES) for p in learn.ACCESS)
        rules,weights = replay.committee(sig,0)
        ix = np.flatnonzero(rules[:,0] == 3)
        w = [int(weights[i]) for i in ix]
        tail = [sum(w[j+1:]) for j in range(len(w))]
        expected = sum(w[i]*tail[j] for i,x in enumerate(ix) for j,y in enumerate(ix)
                       if rules[x,7] != rules[y,7]) / (sum(w)*(sum(w)+sum(tail)))
        self.assertEqual(replay.choose(sig,6,0,{0:3},[7],"targeted")[7],round(expected,12))

    def test_no_promotion_on_tied_active_control(self):
        cfg = {**self.cfg, "bootstrap":100}
        cells = np.array(["chain","interrupt","transfer","id","unknown","cascade"])
        ones = np.ones((100,len(cells)),dtype=bool)
        arrays = {(a,m):ones.copy() if a in ("targeted","weighted") else ~ones
                  for a in replay.ARMS for m in ("complete","successes")}
        effects,decision = assess(cfg,arrays,cells,"weighted")
        self.assertTrue(decision["consistent"])
        self.assertFalse(decision["promotion"])
        self.assertEqual(effects["strongest"]["ties"],100)
        arrays["random","complete"][:21]=True
        self.assertFalse(assess(cfg,arrays,cells,"weighted")[1]["consistent"])

    def test_checkpoint_separate_from_final_seal(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"models.bin").write_bytes(b"a")
            save(root/"checkpoint.json",{"sha256":index(root)})
            (root/"cases.gz").write_bytes(b"b")
            check(root,"checkpoint.json")
            save(root/"receipt.json",{"sha256":index(root)})
            check(root)
            (root/"cases.gz").write_bytes(b"c")
            with self.assertRaises(ValueError):
                check(root)


if __name__ == "__main__":
    unittest.main()
