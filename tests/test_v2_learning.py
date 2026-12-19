import unittest
from collections import Counter

from counterpoint.export import encode
from challenge import learn, domain


class Learning(unittest.TestCase):
    def test_matched_access(self):
        calls = []

        def label(w):
            calls.append(w)
            return domain.trace(w)[-1]

        programs, ledger = learn.learn(label, 281, [4, 16, 32])
        self.assertEqual(len(ledger["common"]), 153)
        self.assertEqual(len(calls), 153 + 64 * len(learn.ARMS))
        self.assertEqual(len(learn.TREE), 17)
        for name, arm in ledger["arms"].items():
            self.assertEqual(len(set(arm["order"])), 32)
            self.assertEqual(len(arm["labels"]), 64)
            self.assertEqual(len(encode(programs[16][name])), 476)
            for w, y in arm["labels"]:
                self.assertEqual(domain.trace(w)[-1], y)
        self.assertEqual(ledger["arms"]["predictive"], ledger["arms"]["original"])
        self.assertEqual(ledger["arms"]["predictive"], ledger["arms"]["uniform"])
        self.assertEqual(learn.learn(lambda w:domain.trace(w)[-1], 281, [16])[0][16], programs[16])

    def test_screens(self):
        _, pool, screen = learn.plan(1013)
        self.assertEqual(Counter(e for _, e in pool), {e:6 for e in range(9)})
        self.assertEqual(len(screen), len(set(pool)))
        self.assertFalse(set(pool) & set(learn.TREE))

    def test_three_step_probe(self):
        sigs = [tuple(domain.trace(p+q)[-1] for q in learn.PROBES) for p in learn.ACCESS]
        self.assertEqual(len(set(sigs)), 18)
        self.assertEqual(len(set(s[:2] for s in sigs)), 9)
        with self.assertRaises(ValueError):
            learn.learn(lambda w: 0, 333, [4])
