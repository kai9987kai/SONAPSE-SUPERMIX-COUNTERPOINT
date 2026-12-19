"""Only synthetic negative keys and small development fixtures are used here."""
from copy import deepcopy
import hashlib
import json
import random
import unittest

import numpy as np

from challenge import domain, layouts, measure
from frontier import cohort


class Cohort(unittest.TestCase):
    def test_reproduction_and_separation(self):
        rng = random.getstate()
        seen = set()
        for split in ("development", "validation", "locked"):
            n = 32
            key = -83773
            groups = cohort.generate(split, key, n)
            self.assertEqual(groups, cohort.generate(split, key, n))
            info = cohort.audit(groups, split, n)
            json.dumps(info)
            cells = cohort.CELLS if split == "locked" else ("id", "unknown")
            self.assertEqual(info["counts"], {c:n for c in cells})
            self.assertEqual(info["groups"], n * len(cells))
            self.assertEqual(info["episodes"], 2 * len(groups))
            old = {bytes(w) for g in layouts.generate(split, key, n) for w in g["words"]}
            words = [bytes(w) for g in groups for w in g["words"]]
            self.assertTrue((old | seen).isdisjoint(words))
            self.assertEqual(info["ticks"], sum(map(len, words)))
            digest = hashlib.sha256(b"".join(bytes([len(w)]) + w for w in words))
            self.assertEqual(info["sha256"], digest.hexdigest())
            seen.update(words)
        self.assertEqual(rng, random.getstate())

    def test_cascade(self):
        groups = cohort.generate("locked", -725, 32)[-32:]
        for g in groups:
            x, y = g["words"]
            self.assertEqual(len(x), 52 + g["delay"])
            self.assertEqual([i for i in range(len(x)) if x[i] != y[i]], [2])
            self.assertEqual(x[3:], y[3:])
            self.assertEqual(sorted(domain.trace(w)[-1] for w in (x,y)), [1,2])
            for w in (x, y):
                active, state = [], 0
                for e in w:
                    if e in layouts.EDITS:
                        active.append(domain.STATES[state][0])
                    state, _ = domain.step(state, e)
                self.assertEqual(active, [True, False, False, True, True])

    def test_reject_contamination(self):
        groups = cohort.generate("locked", -8383, 32)
        for change in (
            lambda g: g.pop(),
            lambda g: g[-1].update(words=deepcopy(g[-5]["words"])),
            lambda g: g[-1].update(cell="transfer"),
            lambda g: g[-2].update(delay=64),
            lambda g: g[-3]["words"][0].pop(),
            lambda g: g[-4]["words"].reverse(),
            lambda g: g[-5]["words"].pop(),
            lambda g: g[-6].update(label=1),
            lambda g: [w.__setitem__(29, domain.ARM) for w in g[-1]["words"]],
            lambda g: [w.__setitem__(44, domain.RESET) for w in g[-1]["words"]],
            lambda g: [w.__setitem__(11, domain.IDLE) for w in g[-1]["words"]],
            lambda g: [w.__setitem__(21, domain.IDLE) for w in g[64]["words"]],
            lambda g: g[32].update(words=deepcopy(g[0]["words"])),
        ):
            changed = deepcopy(groups)
            change(changed)
            with self.assertRaises(ValueError):
                cohort.audit(changed, "locked", 32)


class Scoring(unittest.TestCase):
    def parity(self, groups, tables):
        fast, reference = cohort.Batch(groups), measure.Batch(groups)
        for rows in tables:
            scores, cases = fast.score(rows)
            expected, records = reference.score(rows)
            self.assertEqual(cases.shape, (len(groups), 2, 2))
            self.assertEqual(cases.dtype, np.int8)
            self.assertEqual(scores, expected)
            np.testing.assert_array_equal(cases, records)
            for metric in ("successes", "complete"):
                np.testing.assert_array_equal(fast.paired(cases, metric),
                                              reference.paired(records, metric))

    def test_all_cells_and_arbitrary_controllers(self):
        rng = np.random.default_rng(751)
        tables = [domain.table()]
        for states in (1, 2, 18, 39):
            # Deliberately allow errors on IDLE, RESET and intermediate reads.
            tables.append(rng.integers([states, 4], size=(states, 13, 2)))
        self.parity(cohort.generate("locked", -1441, 32), tables)
        self.parity(cohort.generate("development", -512, 32), tables)

    def test_padding_boundaries_and_late_errors(self):
        groups = [dict(cell="id", words=[[8] * i, [8] * (i-1) + [9]])
                  for i in range(1, 128)]
        self.parity(groups, [domain.table(), [[(0, 0)] * 13], [[(0, 3)] * 13]])
        _, cases = cohort.Batch(groups).score([[(0, 0)] * 13])
        self.assertEqual(cases[-1].tolist(), [[0, -1], [0, 126]])
        for word in ([], [8] * 128):
            with self.assertRaises(ValueError):
                cohort.Batch([dict(cell="id", words=[word, word])])
