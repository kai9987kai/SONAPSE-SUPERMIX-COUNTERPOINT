"""Synthetic negative-key fixtures only. No registered campaigns or training."""
from copy import deepcopy
from hashlib import sha256
import json
import random
import unittest

from challenge import domain as d, measure
from horizon import cohort
from pinpoint import cohort as previous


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


class HorizonCohort(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = cohort.generate("locked", -124974, 32)

    def test_reproduction_and_separation(self):
        state = random.getstate()
        seen = set()
        for split in ("development","validation","locked"):
            groups = cohort.generate(split, -124974, 32)
            self.assertEqual(groups, cohort.generate(split, -124974, 32))
            old = previous.generate(split, -124974, 32)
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
        cues = dict(mirror={d.SWAP,d.CANCEL}, vacancy={d.CANCEL,d.RESET},
                    echo={d.ARM,d.IDLE})
        for g in self.groups[-128:]:
            cell, delay = g["cell"], g["delay"]
            x,y = g["words"]
            self.assertTrue(120 <= len(x) == len(y) <= 127)
            self.assertEqual(x[-1-delay:], y[-1-delay:])
            self.assertEqual(y[-1-delay:-1], [d.IDLE]*delay)
            cue, = [j for j in range(len(x)) if x[j] != y[j]]
            if cell != "splice":
                self.assertEqual({x[cue],y[cue]}, cues[cell])
            labels = sorted(d.trace(w)[-1] for w in (x,y))
            self.assertIn(labels, ([1,3], [2,3]) if cell == "vacancy" else ([1,2],))
            histories = []
            for w in (x,y):
                states, active, spent = inspect(w)
                histories.append(states)
                self.assertGreaterEqual(min(len(active), len(spent)), 6)
                self.assertGreaterEqual(sum(w[j-1] in (d.SWAP,d.FLIP_A) for j in spent), 6)
                if cell == "echo":
                    self.assertEqual(d.trace(x[:cue+4]),d.trace(y[:cue+4]))
                    edits = [j for j in active if j > cue+3]
                    self.assertEqual(len(edits) % 2, 0)
                    for a,b in zip(edits[::2],edits[1::2]):
                        self.assertEqual(w[a],w[b])
                        self.assertEqual(states[a-1][1:], states[b][1:])
                        self.assertTrue({d.QUERY_A,d.QUERY_B} <= set(w[a:b]))
                if cell == "splice":
                    self.assertGreaterEqual(w[:cue].count(d.RESET), 4)
                    self.assertEqual(w[cue-4:cue-2], [d.ARM, d.RESET])
                    self.assertIn(cue-2, spent)
                    self.assertNotIn(d.RESET,w[cue:])
            if cell in ("mirror","vacancy"):
                # These relations last until the final distractor write.
                for j in range(cue, len(x)-delay-3):
                    a,b = histories[0][j][1:], histories[1][j][1:]
                    if cell == "mirror":
                        self.assertTrue(all(u+v == 1 for u,v in zip(a,b)))
                    else:
                        self.assertEqual(sorted((a.count(None), b.count(None))), [1,2])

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
            lambda g: g[-2].update(cell="mirror"),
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
