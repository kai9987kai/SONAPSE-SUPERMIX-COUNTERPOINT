import unittest
from counterpoint import refine, oracle, export
from counterpoint.benchmark import trace
from tools.verify_witness import check_candidate


class Replay(unittest.TestCase):
    def test_budget(self):
        samples = refine.probes()
        self.assertEqual(len(samples), 189)
        self.assertFalse(any(w[-1] == 11 and max(w[:-1], default=0) > 3 for w in samples))
        tables, log = refine.extract([trace(w)[-1] for w in samples], 11)
        self.assertEqual(len(log["base"]), 20)
        self.assertEqual(len(log["signatures"]), 9)
        for arm in refine.ARMS:
            self.assertEqual(len(log["replays"][arm]), 20 if arm != "all_edges" else 61)
            self.assertEqual(tables[arm], export.decode(export.encode(tables[arm])))
        self.assertEqual(check_candidate(tables["all_edges"]), (9, []))
        self.assertGreater(len(log["mismatches"]), 0)
        self.assertEqual(log["residual"]["targeted"], 0)

    def test_teacher_collapse(self):
        tables, log = refine.extract([3] * 189, 1)
        self.assertEqual(len(tables["targeted"]), 1)
        self.assertTrue(check_candidate(tables["targeted"])[1])
        with self.assertRaises(ValueError):
            refine.extract([3], 1)

    def test_round_robin(self):
        edges = [(0, x) for x in range(5)]
        bad = [(2, 0, edges[0]), (2, 0, edges[1]), (2, 1, edges[2]), (3, 0, edges[3])]
        self.assertEqual(refine.select(bad, edges, 2), [edges[0], edges[2]])
