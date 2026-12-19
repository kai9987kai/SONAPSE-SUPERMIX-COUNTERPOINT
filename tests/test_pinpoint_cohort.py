"""Negative synthetic keys only. No registered histories are generated here."""
from copy import deepcopy
from hashlib import sha256
import json
import random
import unittest

from challenge import domain as d, measure
from focus import cohort as previous
from pinpoint import cohort


class PinpointCohort(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = cohort.generate("locked", -37209, 32)

    def test_reproduction_and_separation(self):
        state = random.getstate()
        seen = set()
        for split in ("development", "validation", "locked"):
            groups = cohort.generate(split, -37209, 32)
            self.assertEqual(groups, cohort.generate(split, -37209, 32))
            old = previous.generate(split, -37209, 32)
            words = [bytes(w) for g in groups for w in g["words"]]
            self.assertTrue(seen.isdisjoint(words))
            self.assertTrue(set(words).isdisjoint(bytes(w) for g in old for w in g["words"]))
            info = cohort.audit(groups, split, 32)
            json.dumps(info)
            cells = cohort.CELLS if split == "locked" else ("id", "unknown")
            self.assertEqual(info["counts"], {c: 32 for c in cells})
            self.assertEqual(info["episodes"], len(set(words)))
            self.assertEqual(info["ticks"], sum(map(len, words)))
            digest = sha256(b"".join(bytes([len(w)]) + w for w in words))
            self.assertEqual(digest.hexdigest(), info["sha256"])
            seen.update(words)
        self.assertEqual(random.getstate(), state)
        for split, n in (("invalid", 32), ("validation", -32), ("locked", 33)):
            with self.assertRaises(ValueError):
                cohort.generate(split, -83, n)

    def test_matched_pairs_and_temporal_roles(self):
        cue = dict(braid=7, burst=1, latch=2, partial=12)
        lengths = {c:set() for c in cohort.PRIMARY}
        for g in self.groups:
            cell = g["cell"]
            if cell not in cue:
                continue
            x, y = g["words"]
            lengths[cell].add(len(x))
            self.assertTrue(110 <= len(x) == len(y) <= 127)
            self.assertEqual([j for j in range(len(x)) if x[j] != y[j]], [cue[cell]])
            self.assertEqual(x[-1-g["delay"]:], y[-1-g["delay"]:])
            self.assertEqual(x[-1-g["delay"]:-1], [d.IDLE]*g["delay"])
            labels = sorted(d.trace(w)[-1] for w in (x, y))
            if cell == "partial":
                self.assertIn(labels, ([1, 3], [2, 3]))
                self.assertEqual(x[4:7], [d.ARM, d.FLIP_A, d.SWAP])
                self.assertEqual(d.trace(x)[10], d.WAIT)
                self.assertEqual(d.trace(x)[11], d.UNKNOWN)
            else:
                self.assertEqual(labels, [1, 2])
            for w in (x,y):
                state = 0
                active, inactive = [], []
                for j, event in enumerate(w):
                    if event in (d.SWAP, d.FLIP_A):
                        (active if d.STATES[state][0] else inactive).append(j)
                    state, _ = d.step(state, event)
                self.assertGreaterEqual(min(len(active),len(inactive)), 5)
                self.assertGreaterEqual(sum(w[i-1] in (6,7) for i in inactive), 5)
                if cell == "braid":
                    for j in range(1, len(active), 4):
                        ops = [w[k] for k in active[j:j+4]]
                        self.assertIn(ops, ([6,7,6,7], [7,6,7,6]))
                if cell == "burst":
                    self.assertTrue(all(w[i] == w[i+1] for i in active))
            if cell == "latch":
                self.assertEqual(d.trace(x[:11]), d.trace(y[:11]))
                self.assertNotEqual(d.trace(x[:13]), d.trace(y[:13]))
        self.assertTrue(all(len(v) >= 5 for v in lengths.values()))

    def test_scoring(self):
        self.assertIs(cohort.Batch, previous.Batch)
        fast, direct = cohort.Batch(self.groups), measure.Batch(self.groups)
        broken = d.table()
        for row in broken:
            row[d.SWAP] = row[d.IDLE]
        for table in (d.table(), broken):
            scores, cases = fast.score(table)
            self.assertEqual((scores,cases.tolist()), direct.score(table))

    def test_tampering(self):
        for mutate in (
            lambda g: g.pop(),
            lambda g: g[-1].update(index=4),
            lambda g: g[-2].update(cell="latch"),
            lambda g: g[-3]["words"].reverse(),
            lambda g: g[-4]["words"][0].pop(),
            lambda g: g[-5]["words"][1].__setitem__(3, 15),
            lambda g: [w.__setitem__(6, d.ARM) for w in g[-1]["words"]],
            lambda g: [w.__setitem__(2, d.CANCEL) for w in g[-33]["words"]],
            lambda g: [w.__setitem__(-2, d.CANCEL) for w in g[-65]["words"]],
            lambda g: [w.__setitem__(7, d.SWAP) for w in g[-97]["words"]],
        ):
            changed = deepcopy(self.groups)
            mutate(changed)
            with self.assertRaises(ValueError):
                cohort.audit(changed, "locked", 32)
