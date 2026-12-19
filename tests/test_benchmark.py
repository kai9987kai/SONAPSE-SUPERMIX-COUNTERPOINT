import unittest
from itertools import product
from counterpoint import baselines as base
from counterpoint.benchmark import generate, audit, trace, decode_views, SPEC, adapter, translate


class Benchmark(unittest.TestCase):
    def test_rule_matches(self):
        for word in product(range(13), repeat=3):
            self.assertEqual(trace(word), base.rule(word))

    def test_development(self):
        a, b = generate("train"), generate("dev")
        self.assertEqual(a, generate("train"))
        audit({"train": a, "dev": b})
        with self.assertRaises(ValueError):
            audit({"train": a, "dev": b[:-1]})
        with self.assertRaises(ValueError):
            from dataclasses import replace
            audit({"dev": [replace(b[0], words=b[0].words * 2)] + b[1:]})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit({"dev": [b[0], replace(b[0], index=1)] + b[2:]})
        views, scores = decode_views(b)
        self.assertEqual(views["canonical"], views["fit1"])
        self.assertLess(scores["blind1"]["correct"], scores["blind1"]["ticks"])
        for group in b:
            for w in group.words:
                self.assertEqual(trace(w), base.rule(w))
            if len(group.words) == 2:
                self.assertEqual(*[base.rolling(w)[-1] for w in group.words])
                self.assertEqual(*[w[-1] for w in group.words])

    def test_decoder(self):
        self.assertFalse(set(SPEC["decoder_calibration"]) & set(SPEC["decoder_test"]))
        for r in (0, 1):
            self.assertEqual(adapter(r), adapter(r, True))
        with self.assertRaises(IndexError):
            translate(b"\\xff", adapter(0))

    def test_calibration(self):
        pairs = [bytes([bit] + [8] * 12 + [9]) for bit in (0, 1)]
        self.assertEqual([base.rule(w)[-1] for w in pairs], [1, 2])
        self.assertEqual([base.rolling(w)[-1] for w in pairs], [3, 3])
        self.assertEqual(base.rule(bytes([1, 0, 5, 9]))[-1], 1)
