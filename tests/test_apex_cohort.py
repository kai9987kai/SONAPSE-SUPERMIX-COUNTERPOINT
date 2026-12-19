"""Synthetic negative-key fixtures only. No registered campaigns or training."""
from copy import deepcopy
from hashlib import sha256
import json
import random
import unittest

from challenge import domain as d, measure
from apex import cohort
from prism import cohort as previous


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


class ApexCohort(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = cohort.generate("locked", -828458, 32)

    def test_reproduction_and_separation(self):
        state = random.getstate()
        seen = set()
        for split in ("development","validation","locked"):
            groups = cohort.generate(split, -828458, 32)
            self.assertEqual(groups, cohort.generate(split, -828458, 32))
            old = previous.generate(split, -828458, 32)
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
                cohort.generate(split, -8458, n)

    def test_composition_invariants(self):
        self.assertEqual(cohort.CELLS, previous.CELLS + cohort.PRIMARY)
        self.assertEqual(len(set(cohort.CELLS)), 26)
        for g in self.groups[-128:]:
            cell, delay = g["cell"], g["delay"]
            x, y = g["words"]
            self.assertTrue(120 <= len(x) == len(y) <= 127)
            self.assertEqual(x[-delay-1:], y[-delay-1:])
            self.assertEqual(x[-delay-1:-1], [d.IDLE]*delay)
            cue, = [j for j in range(len(x)) if x[j] != y[j]]
            tx, ty = d.trace(x), d.trace(y)
            self.assertEqual(tx[:-1], ty[:-1])
            self.assertEqual(tx[0], d.UNKNOWN)
            labels = sorted((tx[-1], ty[-1]))
            self.assertIn(labels, ([1,3], [2,3]) if cell == "shadow" else ([1,2],))
            histories = []
            for w in (x, y):
                states, active, spent = inspect(w)
                histories.append(states)
                self.assertGreaterEqual(min(len(active), len(spent)), 10)
                self.assertGreaterEqual(sum(w[j-1] in (d.SWAP,d.FLIP_A) for j in spent), 10)
                for op in (d.SWAP, d.FLIP_A):
                    self.assertGreaterEqual(sum(w[j] == op for j in active), 4)
                if cell == "veto":
                    cancelled = [j for j in spent if w[j-2:j] == [d.ARM, d.CANCEL]]
                    self.assertGreaterEqual(len(cancelled), 5)
                    self.assertEqual(w[cue+5], d.FLIP_A)
                if cell == "detour":
                    outward = [w[j] for j in active if j < cue]
                    returning = [w[j] for j in active if j > cue+1]
                    self.assertEqual(returning, outward[::-1])
                    restored = states[cue][0] is False
                    start = cue - 3 - 5*len(outward)
                    self.assertEqual(states[start][1:] == states[-1][1:], restored)
            a, b = histories
            self.assertTrue(all(s != t for s,t in zip(a[cue:], b[cue:])))
            if cell == "crossing":
                self.assertEqual({x[cue], y[cue]}, {d.SWAP,d.IDLE})
                for j in range(cue, len(x)-delay-3):
                    self.assertEqual(tuple(1-v for v in a[j][1:]), b[j][1:])
                self.assertEqual(sum(u != v for u,v in zip(a[-1], b[-1])), 1)
            if cell == "veto":
                self.assertEqual({x[cue], y[cue]}, {d.CANCEL,d.IDLE})
                for j in range(cue, cue+5):
                    self.assertEqual(a[j][1:], b[j][1:])
                self.assertNotEqual(a[cue+5][1], b[cue+5][1])
            if cell == "shadow":
                self.assertEqual({x[cue], y[cue]}, {d.RESET,d.IDLE})
                for j in range(cue+3,len(x)):
                    self.assertEqual(a[j][1:].count(None) + b[j][1:].count(None), 1)
                    self.assertEqual(sum(u != v for u,v in zip(a[j],b[j])), 1)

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
            lambda g: g[-2].update(cell="crossing"),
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
