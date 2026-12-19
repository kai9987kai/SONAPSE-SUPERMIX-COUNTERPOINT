import json
import unittest

from counterpoint import events as e, export, synthesis
from tools.verify_witness import check_candidate


class BoundedSynthesis(unittest.TestCase):
    def test_bounds_and_independent_product(self):
        table, report = synthesis.solve()
        self.assertEqual(check_candidate(table), (9, []))
        self.assertEqual(len(export.encode(table)), 242)
        self.assertEqual(report, json.loads(json.dumps(report)))
        self.assertEqual((table, report), synthesis.solve())
        self.assertEqual([b["bound"] for b in report["bounds"]], list(range(1, 10)))
        self.assertEqual([b["status"] for b in report["bounds"]], ["unsat"] * 8 + ["sat"])
        self.assertEqual(report["nodes"], sum(b["nodes"] for b in report["bounds"]))
        self.assertEqual(report["charged_labels"], 468)
        self.assertEqual(report["distinct_words"], 444)
        self.assertEqual(report["ticks"], 1443)
        self.assertEqual(report["prefixes"], 118)

    def test_changed_probe_changes_candidate(self):
        # A valid successor signature can still encode the wrong transition.
        rows = synthesis._observations(synthesis._experiments(), synthesis._answer)
        pair = (e.SET_A0, e.DISTRACTOR)
        rows[pair][e.QUERY_A] = e.RIGHT
        table, stats = synthesis._search(rows, 9)
        self.assertEqual(stats["status"], "sat")
        _, trace = check_candidate(table)
        self.assertEqual([event[0] for event in trace], [*pair, e.QUERY_A])

        # B is unset, so no anchor has this extra XOR answer.
        rows[pair][e.QUERY_XOR] = e.LEFT
        table, stats = synthesis._search(rows, 9)
        self.assertIsNone(table)
        self.assertEqual(stats["status"], "unsat")

    def test_inconsistent_repeat(self):
        replies = iter([e.LEFT, e.RIGHT])
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            synthesis._observations([(e.QUERY_A,)] * 2, lambda _: next(replies))
