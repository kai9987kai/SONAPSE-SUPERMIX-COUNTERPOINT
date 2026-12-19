"""Synthetic V9 reports only. No campaign or held-out histories required."""
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from counterpoint.io import index, packed, read, save
from tools.delta_behavior import CELLS, PRIMARY, summarize


class DeltaBehavior(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = root = Path(folder.name)
        # IDs 0 and 3 are different exact programs. The others miss disjoint
        # groups. Errors can occur in either member despite correct final answers.
        rows = np.ones((5, len(CELLS), 32, 2, 2), dtype=np.int8)
        rows[..., 1] = -1
        rows[1, 0, 0, 0, 1] = 0
        rows[1, -4:, :4, 0, 1] = 2
        rows[2, -4:, 20:24, 1, 1] = 5
        rows[2, -4:, 28:32, 1, 1] = 6
        rows[4, -4:, 8:12, 0, 1] = 3
        self.cases = rows.tobytes()
        scores = [{c: dict(groups=32, complete=32-int((cell[..., 1] >= 0).any(1).sum()))
                   for c, cell in zip(CELLS, table)} for table in rows]
        (root/"scores.json.gz").write_bytes(packed(scores))
        save(root/"products.json", [{"witness": w} for w in [[], [1], [2], [], [4]]])
        pairs = [(1, 2), (1, 2), (2, 1), (1, 4), (0, 1), (2, 0), (0, 0), (1, 1), (3, 0)]
        cfg = dict(seeds=list(range(len(pairs))), version=9, focal=[1, 2],
                   locked={"n": 32}, panels={"a": {}, "b": {}})
        save(root/"start.json", dict(mode="locked", config=cfg))
        ids = {}
        for panel in cfg["panels"]:
            ids[panel] = {str(i): {"1": dict(targeted=a, local=b), "2": dict(targeted=b, local=a)}
                          for i, (a, b) in enumerate(pairs)}
            pairs = [(b, a) for a, b in pairs]
        save(root/"ids.json", ids)
        self.seal(self.cases)

    def seal(self, cases):
        (self.root/"cases.gz").write_bytes(gzip.compress(cases, mtime=0))
        save(self.root/"receipt.json", dict(sha256=index(self.root, skip=("receipt.json",))))

    def test_weighted_classes_and_pairs(self):
        panels = summarize(self.root)["panels"]
        row = panels["a"]["1"]
        self.assertEqual(row, panels["b"]["2"])
        self.assertEqual(panels["b"]["1"], panels["a"]["2"])
        groups = row["programs"]
        self.assertEqual(groups["unchanged"]["seeds"], 2)
        self.assertEqual(groups["both_exact"]["seeds"], 1)
        self.assertEqual(groups["exact_repairs"]["net_pairs"], 16)
        self.assertEqual(groups["exact_regressions"]["net_pairs"], -32)
        self.assertEqual(groups["both_inexact"], dict(seeds=4, wins=2, ties=1, losses=1,
                                                      gained_pairs=96, lost_pairs=80, net_pairs=16))
        self.assertEqual(panels["a"]["2"]["programs"]["both_inexact"]["gained_pairs"], 80)
        self.assertEqual(row["primary"]["pairs"], 9 * 32 * len(PRIMARY))
        self.assertEqual(row["primary"]["targeted"], 8/9)
        self.assertEqual(row["primary"]["gain"], 0)
        self.assertEqual(row["primary"]["gained_pairs"], 112)
        self.assertEqual(row["by_family"][CELLS[0]]["gain"], -1/(9*32))
        strata = row["by_pattern"]
        self.assertEqual(strata["flip_only"]["no_cancel"]["gain"], -1/9)
        self.assertEqual(strata["flip_only"]["cancel"]["gain"], 0)
        self.assertEqual(strata["swap_only"]["cancel"]["targeted"], 7/9)
        self.assertEqual(strata["swap_swap_flip_flip"]["no_cancel"]["gain"], 1/9)
        self.assertEqual(strata["flip_swap"]["cancel"]["local"], 7/9)

    def test_reject_inconsistent_inputs(self):
        for data in [self.cases[:-1], self.cases+b"x", bytes(len(self.cases))]:
            self.seal(data)
            with self.assertRaises(ValueError):
                summarize(self.root)
        self.seal(self.cases)
        receipt = read(self.root/"receipt.json")
        receipt["sha256"]["cases.gz"] = "changed"
        save(self.root/"receipt.json", receipt)
        with self.assertRaisesRegex(ValueError, "changed archive input cases.gz"):
            summarize(self.root)
