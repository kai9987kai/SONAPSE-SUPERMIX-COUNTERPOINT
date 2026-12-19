import json
import unittest

import numpy as np

from focus.stats import PRIMARY, contrast, gate


class FocusStatsTest(unittest.TestCase):
    def test_four_family_estimand(self):
        self.assertEqual(tuple(PRIMARY), ("relay", "rearm", "recovery", "masked"))
        cells = np.repeat([*PRIMARY, "cascade", "chain", "unknown"], [1, 2, 3, 4, 1, 1, 1])
        delta = np.array([[1] * 10 + [-1] * 3, [-1] * 13,
                          [1, -1, -1] + [0] * 7 + [-1] * 3])
        result = contrast(delta > 0, delta < 0, cells, 503, 54)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(result["targeted"], 5/12)
        self.assertEqual(result["baseline"], 5/12)
        self.assertEqual(result["gain"], 0)
        self.assertEqual(result["per_seed"], [1, -1, 0])
        self.assertEqual(result["leave_one_out"], [-.5, .5, 0])
        self.assertEqual([result[k] for k in ("wins", "ties", "losses")], [1, 1, 1])
        self.assertEqual((result["only_targeted"], result["only_baseline"]), (11, 12))
        self.assertEqual(result["ci95"], [0, 0])
        self.assertEqual(result["by_cell"]["chain"], -1)
        self.assertEqual(result["by_cell"]["rearm"], -1/3)
        reduced = delta[:, :10]
        primary = contrast(reduced > 0, reduced < 0, cells[:10], 503, 54)
        self.assertEqual({k: v for k, v in result.items() if k != "by_cell"},
                         {k: v for k, v in primary.items() if k != "by_cell"})

    def test_explicit_four_stratum_bootstrap(self):
        rng = np.random.default_rng(809)
        cells = np.array([*PRIMARY, *reversed(PRIMARY), "rearm", "masked", "masked"])
        delta = rng.integers(-1, 2, (7, len(cells)))
        n, draws, seed = len(delta), 511, 914
        result = contrast(delta > 0, delta < 0, cells, draws, seed)
        seed_rng, *streams = map(np.random.default_rng, np.random.SeedSequence(seed).spawn(5))
        seed_counts = seed_rng.multinomial(n, [1/n] * n, size=draws)
        fixed, sampled = [], []
        for cell, stream in zip(PRIMARY, streams):
            panel = delta[:, cells == cell]
            m = panel.shape[1]
            idx = stream.integers(m, size=(draws, m))
            sampled.append(panel[:, idx].mean(axis=2).T)
            fixed.append(panel.mean(axis=1))
        fixed, sampled = np.mean(fixed, axis=0), np.mean(sampled, axis=0)
        expected = {"ci95": sampled.mean(1), "crossed95": (sampled * seed_counts).mean(1),
                    "seed95": (fixed * seed_counts).mean(1)}
        for key, sample in expected.items():
            np.testing.assert_allclose(result[key], np.quantile(sample, [.025, .975]),
                                       rtol=0, atol=1e-14)

    def test_compressed_patterns_and_arm_reversal(self):
        cells = np.repeat(PRIMARY, 64)
        d = np.tile([1] * 40 + [-1] * 24, (5, 4))
        a = contrast(d > 0, d < 0, cells, 601, 98)
        b = contrast(d < 0, d > 0, cells, 601, 98)
        self.assertEqual(a, contrast(d > 0, d < 0, cells, 601, 98))
        self.assertEqual(a["gain"], .25)
        self.assertEqual(a["seed95"], [.25, .25])
        self.assertEqual(a["crossed95"], a["ci95"])
        self.assertLess(a["ci95"][0], a["gain"])
        np.testing.assert_allclose(a["ci95"], -np.array(b["ci95"])[::-1])

    def test_strict_win_gate(self):
        for n, passed in ((204, False), (205, True)):
            scores = np.zeros((256, 4), bool)
            scores[:n] = True
            result = contrast(scores, np.zeros_like(scores), PRIMARY, 503, 11)
            self.assertEqual(gate(result), {"pass": passed, "wins": passed,
                                            "required_wins": 205, "families": True,
                                            "crossed": True})
            self.assertEqual(result["ties"], 256 - n)
        self.assertFalse(gate(dict(result, crossed95=[0, 1]))["pass"])
        scores[:, 3] = False
        missing = contrast(scores, np.zeros_like(scores), PRIMARY, 503, 11)
        self.assertTrue(gate(missing)["wins"])
        self.assertFalse(gate(missing)["families"])
        self.assertFalse(gate(missing)["pass"])
        with self.assertRaises(ValueError):
            gate(dict(result, wins=256))
        for value in (0, -1, 1.1, True):
            with self.assertRaises(ValueError):
                gate(result, value)

    def test_invalid_input(self):
        x = np.zeros((2, 4), bool)
        for args in ((x[:1], x[:1], PRIMARY, 2, 0), (x, x[:, :3], PRIMARY, 2, 0),
                     (x.astype(int), x, PRIMARY, 2, 0), (x, x, PRIMARY[:3], 2, 0),
                     (x, x, [*PRIMARY[:3], "unknown"], 2, 0),
                     (x, x, [*PRIMARY[:3], "typo"], 2, 0),
                     (x, x, PRIMARY, 0, 0), (x, x, PRIMARY, 1, -1)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                contrast(*args)
