"""Synthetic negative-key fixtures only. No registered campaigns or training."""
from copy import deepcopy
from hashlib import sha256
import json
import random
import unittest

from challenge import domain as d, measure
from prism import cohort
from horizon import cohort as previous


def inspect(w):
    """Independent state checks, using the task interpreter for each tick."""
    state = 0
    rows, armed, inactive = [], [], []
    for j,event in enumerate(w):
        if event in (d.SWAP, d.FLIP_A):
            (armed if d.STATES[state][0] else inactive).append(j)
        state,_ = d.step(state,event)
        rows.append(d.STATES[state])
    return rows, armed, inactive


class PrismCohort(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = cohort.generate("locked", -727974, 32)

    def test_reproduction_and_separation(self):
        state = random.getstate()
        seen = set()
        for split in ("development","validation","locked"):
            groups = cohort.generate(split, -727974, 32)
            self.assertEqual(groups, cohort.generate(split, -727974, 32))
            old = previous.generate(split, -727974, 32)
            words = [bytes(w) for g in groups for w in g["words"]]
            self.assertTrue(seen.isdisjoint(words))
            self.assertTrue(set(words).isdisjoint(bytes(w) for g in old for w in g["words"]))
            info = cohort.audit(groups, split, 32)
            json.dumps(info)
            cells = cohort.CELLS if split == "locked" else ("id","unknown")
            self.assertEqual(info["counts"], {c:32 for c in cells})
            self.assertEqual(info["episodes"], len(set(words)))
            self.assertEqual(info["ticks"], sum(map(len, words)))
            digest = sha256(b"".join(bytes([len(w)]) + w for w in words))
            self.assertEqual(digest.hexdigest(), info["sha256"])
            seen.update(words)
        self.assertEqual(random.getstate(), state)
        for split,n in (("invalid", 32), ("validation", -32), ("locked", 33)):
            with self.assertRaises(ValueError):
                cohort.generate(split, -974, n)

    def test_composition_invariants(self):
        cues = dict(handoff={d.ARM,d.CANCEL}, orbit={d.SWAP,d.IDLE},
                    residue={d.ARM,d.RESET})
        self.assertEqual(cohort.CELLS, previous.CELLS + cohort.PRIMARY)
        self.assertEqual(len(set(cohort.CELLS)), 22)
        for g in self.groups[-128:]:
            cell, delay = g["cell"], g["delay"]
            x, y = g["words"]
            self.assertTrue(120 <= len(x) == len(y) <= 127)
            self.assertEqual(x[-1-delay:], y[-1-delay:])
            self.assertEqual(y[-1-delay:-1], [d.IDLE]*delay)
            cue, = [j for j in range(len(x)) if x[j] != y[j]]
            if cell == "occlusion":
                self.assertEqual(x[cue] ^ y[cue], 2)
            else:
                self.assertEqual({x[cue], y[cue]}, cues[cell])
            labels = sorted(d.trace(w)[-1] for w in (x,y))
            self.assertIn(labels, ([1,3], [2,3]) if cell == "occlusion" else ([1,2],))
            histories = []
            for w in (x,y):
                states, active, spent = inspect(w)
                histories.append(states)
                self.assertGreaterEqual(min(len(active), len(spent)), 8)
                self.assertGreaterEqual(sum(w[j-1] in (d.SWAP,d.FLIP_A) for j in spent), 8)
                if cell == "handoff":
                    edits = [j for j in active if j > cue+1]
                    for j in edits:
                        self.assertEqual(w[j-2], d.ARM)
                        self.assertLess(w[j-1], 4)
                        self.assertIn(d.QUERY_XOR, w[j+2:j+4])
                        overwrite, = [v for v in w[j+2:j+4] if v != d.QUERY_XOR]
                        self.assertEqual(w[j-1] ^ overwrite, 3 if w[j] == d.SWAP else 1)
                if cell == "orbit":
                    edits = [j for j in active if j > cue+2]
                    ops = [w[j] for j in edits]
                    self.assertEqual(ops, ops[::-1])
                    for a,b in zip(edits,reversed(edits)):
                        self.assertEqual(states[a-1][1:], states[b][1:])
                if cell == "residue":
                    resets = [j for j in range(cue) if w[j] == d.RESET]
                    self.assertGreaterEqual(len(resets), 4)
                    for j in resets:
                        self.assertEqual(w[j-1], d.ARM)
                        self.assertIn(j+1, spent)
                    self.assertNotIn(d.RESET, w[cue+1:])
            a, b = histories
            if cell == "occlusion":
                for j in range(cue, len(x)-delay-3):
                    self.assertEqual(a[j][1:].count(None), 1)
                    self.assertEqual(b[j][1:].count(None), 1)
                    self.assertNotEqual(a[j][1] is None, b[j][1] is None)
            if cell == "residue":
                self.assertEqual(a[cue+3][1:], b[cue+3][1:])
                self.assertNotEqual(a[cue+3][0], b[cue+3][0])
                self.assertNotEqual(a[cue+4][1], b[cue+4][1])

    def test_scoring_matches_reference(self):
        self.assertIs(cohort.Batch, previous.Batch)
        fast, direct = cohort.Batch(self.groups), measure.Batch(self.groups)
        broken = d.table()
        for row in broken:
            row[d.CANCEL] = row[d.IDLE]
        for table in (d.table(), broken):
            scores,cases = fast.score(table)
            self.assertEqual((scores,cases.tolist()),direct.score(table))

    def test_tampering(self):
        for mutate in (
            lambda g: g.pop(),
            lambda g: g[-1].update(index=True),
            lambda g: g[-2].update(cell="handoff"),
            lambda g: g[-3]["words"].reverse(),
            lambda g: g[-4]["words"][0].pop(),
            lambda g: g[-5]["words"][1].__setitem__(3, 15),
            lambda g: [w.__setitem__(-2, d.CANCEL) for w in g[-33]["words"]],
            lambda g: [w.__setitem__(0, d.ARM) for w in g[-65]["words"]],
            lambda g: g[-97]["words"].__setitem__(1, g[-97]["words"][0]),
        ):
            changed = deepcopy(self.groups)
            mutate(changed)
            with self.assertRaises(ValueError):
                cohort.audit(changed,"locked",32)
