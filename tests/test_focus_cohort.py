"""Small synthetic fixtures with negative keys, isolated from all campaign inputs."""
from copy import deepcopy
from hashlib import sha256
import json
import random
import unittest

from challenge import domain as d, layouts, measure
from focus import cohort
from frontier import cohort as previous


def active_edits(w):
    """Find executed positions directly from command bytes."""
    active = []
    armed = False
    for j, e in enumerate(w):
        if e == d.ARM:
            armed = True
        elif e in (d.RESET, d.CANCEL):
            armed = False
        elif e in layouts.EDITS:
            if armed:
                active.append(j)
            armed = False
    return active


class FocusCohort(unittest.TestCase):
    def test_splits(self):
        original = random.getstate()
        seen = set()
        for split in ("development", "validation", "locked"):
            cells = cohort.CELLS if split == "locked" else ("id", "unknown")
            pairs = cohort.generate(split, -91971, 32)
            self.assertEqual(pairs, cohort.generate(split, -91971, 32))
            old = previous.generate(split, -91971, 32)
            old_words = {bytes(w) for g in old for w in g["words"]}
            info = cohort.audit(pairs, split, 32)
            json.dumps(info)
            self.assertEqual(info["counts"], {cell:32 for cell in cells})
            self.assertEqual(info["groups"], len(cells)*32)
            words = [bytes(w) for g in pairs for w in g["words"]]
            self.assertEqual(len(words), info["episodes"])
            self.assertEqual(sum(map(len, words)), info["ticks"])
            self.assertTrue((seen | old_words).isdisjoint(words))
            digest = sha256(b"".join(bytes([len(w)]) + w for w in words))
            self.assertEqual(digest.hexdigest(), info["sha256"])
            seen.update(words)
        self.assertEqual(original, random.getstate())
        for split, n in (("development", 31), ("other", 32), ("locked", 0)):
            with self.assertRaises(ValueError):
                cohort.generate(split, -12, n)

    def test_visible_edits(self):
        pairs = cohort.generate("locked", -24882, 64)
        cohort.audit(pairs, "locked", 64)
        for g in pairs:
            cell = g["cell"]
            if cell not in cohort.PRIMARY:
                continue
            x, y = g["words"]
            self.assertEqual(len(x), len(y))
            self.assertLessEqual(len(x), 127)
            self.assertEqual(sum(u != v for u, v in zip(x, y)), 1)
            self.assertEqual(x[-1-g["delay"]:], y[-1-g["delay"]:])
            self.assertEqual(x[-1-g["delay"]:-1], [d.IDLE] * g["delay"])
            self.assertEqual(sorted(d.trace(w)[-1] for w in (x,y)), [1,2])
            positions = [active_edits(w) for w in (x, y)]
            self.assertEqual(sorted(map(len, positions)), [6, 7 if cell == "rearm" else 6])
            self.assertEqual(positions[0][-6:], positions[1][-6:])
            # Suppress each operation separately while consuming the pending flag.
            # Its omission must change a measured action in at least one history.
            for j in set(positions[0]) | set(positions[1]):
                def observable(w):
                    return d.trace(w) != d.trace(w[:j] + [d.CANCEL] + w[j+1:])
                self.assertTrue(observable(x) or observable(y))
            if cell == "rearm":
                self.assertEqual(d.trace(x[:11]), d.trace(y[:11]))
            elif cell == "recovery":
                self.assertEqual(x.count(d.RESET), 1)
                self.assertEqual(x.index(d.RESET)+4, next(i for i in range(len(x)) if x[i] != y[i]))
            elif cell == "masked":
                self.assertEqual(sum(e < d.ARM for e in x), 1)
                self.assertTrue(all(a == d.UNKNOWN for e,a in zip(x,d.trace(x)) if e == d.QUERY_XOR))
            else:
                for w in (x, y):
                    state, writes = 0, 0
                    for e in w:
                        if e < d.ARM:
                            self.assertNotEqual(d.STATES[state][1 + e//2], e % 2)
                            writes += 1
                        state, _ = d.step(state, e)
                    self.assertEqual(writes, 7)

    def test_scorer(self):
        groups = cohort.generate("locked", -23237, 32)
        self.assertIs(cohort.Batch, previous.Batch)
        batch, direct = cohort.Batch(groups), measure.Batch(groups)
        rows = d.table()
        rows[0][d.ARM] = (0, d.WAIT)
        for program in (d.table(), rows, [[(0, d.UNKNOWN)] * 13]):
            scores, cases = batch.score(program)
            self.assertEqual((scores, cases.tolist()), direct.score(program))

    def test_tampering(self):
        groups = cohort.generate("locked", -99641, 32)
        for change in (
            lambda g: g.pop(),
            lambda g: g[-1].update(cell="relay"),
            lambda g: g[-2].update(index=7),
            lambda g: g[-3].update(delay=64),
            lambda g: g[-4]["words"][0].pop(),
            lambda g: g[-5].update(words=deepcopy(g[-5-32]["words"])),
            lambda g: g[-6]["words"].reverse(),
            lambda g: g[-7]["words"][0].__setitem__(0, -1),
            lambda g: [w.__setitem__(2, d.IDLE) for w in g[-8]["words"]],
            lambda g: [w.__setitem__(w.index(d.RESET), d.CANCEL) for w in g[-33]["words"]],
            lambda g: [w.__setitem__(6, d.ARM) for w in g[-65]["words"]],
            lambda g: [w.__setitem__(-2, d.ARM) for w in g[-97]["words"]],
        ):
            changed = deepcopy(groups)
            change(changed)
            with self.assertRaises(ValueError):
                cohort.audit(changed, "locked", 32)
