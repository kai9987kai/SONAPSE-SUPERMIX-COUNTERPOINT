"""All layout tests use synthetic negative keys, never the campaign keys."""
from copy import deepcopy
import random
import unittest

from challenge import domain as d, layouts as layouts


class PendingEdits(unittest.TestCase):
    def test_latched_edits(self):
        # Pending persists through read and write, then clears even on an empty edit.
        self.assertEqual(d.trace([4, 9, 8, 0, 7, 9, 7, 9]), bytes([0, 3, 0, 0, 0, 2, 0, 2]))
        self.assertEqual(d.trace([4, 7, 0, 7, 9])[-1], 1)
        self.assertEqual(d.trace([4, 1, 2, 5, 6, 9, 10, 11])[-3:], bytes([2, 1, 2]))
        self.assertEqual(d.trace([1, 4, 6, 9, 10, 11])[-3:], bytes([3, 2, 3]))
        self.assertEqual(d.trace([4, 12, 0, 7, 9])[-1], 1)
        self.assertEqual(d.trace([1, 3, 4, 12, 9, 10, 11])[-3:], bytes([3, 3, 3]))

    def test_wire(self):
        rows = d.table()
        self.assertEqual(len(rows), 18)
        for s, row in enumerate(rows):
            self.assertEqual(len(row), 13)
            self.assertEqual(row[12], (0, 0))
            self.assertEqual(row[8], (s, 0))
            for x, expected in enumerate(row):
                self.assertEqual(d.step(s, x), expected)
        rows[0][4] = (0, 0)
        self.assertEqual(d.step(0, 4), (9, 0))
        for state, event in [(-1, 2), (18, 1), (False, 0), (0, 13), (0, -1), (0, 1.0)]:
            with self.assertRaises(ValueError):
                d.step(state, event)


class PairedLayouts(unittest.TestCase):
    def test_reproduction_and_isolation(self):
        state = random.getstate()
        histories = set()
        for split in ("development", "validation", "locked"):
            groups = layouts.generate(split, -1303, 64)
            self.assertEqual(groups, layouts.generate(split, -1303, 64))
            result = layouts.audit(groups, split, 64)
            self.assertEqual(result["groups"], 64*(5 if split == "locked" else 2))
            for g in groups:
                a, b = g["words"]
                self.assertEqual(a[-9:], b[-9:])
                self.assertEqual(sum(x != y for x, y in zip(a, b)), 1)
                if g["cell"] == "unknown":
                    self.assertEqual(sum(d.trace(w)[-1] == 3 for w in (a, b)), 1)
                else:
                    self.assertEqual(sorted(d.trace(w)[-1] for w in (a, b)), [1, 2])
                for w in (a, b):
                    positions = [i for i, e in enumerate(w) if e in (6, 7)]
                    if g["cell"] in ("id", "unknown"):
                        self.assertEqual(len(positions), 1)
                    else:
                        self.assertEqual(len(positions), 2)
                        self.assertTrue(set(w[positions[0]+1:positions[1]]) & {4, 5, 12})
                    self.assertNotIn(bytes(w), histories)
                    histories.add(bytes(w))
        self.assertEqual(state, random.getstate())

    def test_reject_tampering(self):
        groups = layouts.generate("locked", -7701, 32)
        for mutation in (
            lambda g: g.pop(),
            lambda g: g[0].update(pair_id=2),
            lambda g: g[2].update(words=deepcopy(g[0]["words"]), delay=g[0]["delay"]),
            lambda g: g[0]["words"][0].__setitem__(-2, 4),
            lambda g: g[32]["words"].pop(),
            lambda g: g[64].update(words=deepcopy(g[0]["words"])),
            lambda g: g[96].update(delay=16),
        ):
            changed = deepcopy(groups)
            mutation(changed)
            with self.assertRaises(ValueError):
                layouts.audit(changed, "locked", 32)
        for split, n in (("test", 32), ("validation", 0), ("development", 31)):
            with self.assertRaises(ValueError):
                layouts.generate(split, -1303, n)
