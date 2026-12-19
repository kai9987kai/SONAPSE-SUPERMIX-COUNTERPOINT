import unittest
from counterpoint.metrics import evaluate, inference, select
from counterpoint.benchmark import generate, trace
from counterpoint.io import ROOT, read


class Metrics(unittest.TestCase):
    def test_no_partial_credit(self):
        group = generate("dev")[0]
        correct = [trace(w) for w in group.words]
        pred = [correct[0], correct[1][:-1] + bytes([3])]
        stats, wins, records = evaluate([group], pred, dict(oracle=correct, gru=pred))
        self.assertEqual(stats["id"]["correct"], 1)
        self.assertEqual(stats["id"]["teacher_agree"], 2)
        self.assertEqual(wins["id"], [0])
        self.assertEqual(records[0][1][1], len(pred[1])-1)

    def test_selection(self):
        item = {"bytes": 242, "id": {"correct": 2, "trials": 2, "successes": 1, "groups": 1}}
        self.assertEqual(select([{"a": item, "b": item}], {"compare":["b","a"]})["comparator"], "b")
        item["bytes"] = 513
        self.assertIsNone(select([{"a": item}], {"compare":["a"]})["comparator"])

    def test_paired(self):
        cfg = read(ROOT / "configs/protocol-v1.json")
        s = {name: {c: [int(name == "targeted")] * 20 for c in ("id", "interleave", "reset")}
             for name in ("plain", "targeted")}
        self.assertEqual(inference([s]*5, "plain", cfg)["ci95"], [1., 1.])
        self.assertEqual(inference([s]*5, "targeted", cfg)["result"], "fail")
        self.assertEqual(inference([s]*4, "plain", cfg)["result"], "inconclusive")
