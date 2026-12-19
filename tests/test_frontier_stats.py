import json
import unittest

import numpy as np

from frontier.stats import SHIFTS, contrast


class FrontierStatsTest(unittest.TestCase):
    def test_equal_weight_unequal_sizes_and_secondary_exclusion(self):
        cells = np.repeat([*SHIFTS, "cascade", "id", "unknown"], [1, 2, 3, 1, 1, 1])
        d = np.array([[1, 1, 1, 0, 0, 0, 1, 1, 1],
                      [-1, 0, 0, -1, -1, -1, 1, 1, 1],
                      [0, 1, 1, -1, -1, -1, 1, 1, 1]])
        target, baseline = d > 0, d < 0
        target[0, 3:6] = baseline[0, 3:6] = True
        result = contrast(target, baseline, cells, 341, 5)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(result["targeted"], 4/9)
        self.assertEqual(result["baseline"], 4/9)
        self.assertEqual(result["gain"], 0)
        self.assertEqual(result["per_seed"], [2/3, -2/3, 0])
        self.assertEqual(result["leave_one_out"], [-1/3, 1/3, 0])
        self.assertEqual([result[k] for k in ("wins", "ties", "losses")], [1, 1, 1])
        self.assertEqual([result[k] for k in ("only_targeted", "only_baseline")], [5, 7])
        self.assertEqual(result.pop("by_cell"), {
            "chain": 0, "interrupt": 2/3, "transfer": -2/3,
            "cascade": 1, "id": 1, "unknown": 1})
        primary = contrast(target[:, :6], baseline[:, :6], cells[:6], 341, 5)
        primary.pop("by_cell")
        self.assertEqual(result, primary)

    def test_seed_vs_layout_uncertainty(self):
        cells = np.repeat(SHIFTS, 2)
        # Sampling seeds independently per cell would shrink the seed interval.
        d = np.array([[1] * 6, [-1] * 6])
        result = contrast(d > 0, d < 0, cells, 2000, 16)
        self.assertEqual(result["ci95"], [0, 0])
        self.assertEqual(result["seed95"], [-1, 1])
        self.assertEqual(result["crossed95"], [-1, 1])
        d = np.array([[1, -1, 0, 0, 0, 0]] * 2)
        result = contrast(d > 0, d < 0, cells, 2000, 16)
        self.assertEqual(result["ci95"], [-1/3, 1/3])
        self.assertEqual(result["seed95"], [0, 0])
        self.assertEqual(result["crossed95"], result["ci95"])
        # Opposing gains cancel under either marginal bootstrap. Resampling
        # both dimensions together is the only way to see this interaction.
        d[1] *= -1
        result = contrast(d > 0, d < 0, cells, 2000, 16)
        self.assertEqual(result["ci95"], [0, 0])
        self.assertEqual(result["seed95"], [0, 0])
        self.assertEqual(result["crossed95"], [-1/3, 1/3])

    def test_dense_against_explicit_paired_resampling(self):
        # Unequal, interleaved cells. Construct each resampled panel literally.
        cells = np.array([*SHIFTS, "chain", "transfer", "transfer"])
        d = np.array([[1, -1, 0, 0, 1, 1], [-1, 0, 1, 1, 0, -1], [0, 1, -1, 0, 1, 0]])
        draws, seed = 509, 811
        result = contrast(d > 0, d < 0, cells, draws, seed)
        srng, *streams = map(np.random.default_rng, np.random.SeedSequence(seed).spawn(4))
        weights = srng.multinomial(3, [1/3]*3, size=draws)
        sampled = []
        for cell, rng in zip(SHIFTS, streams):
            panel = d[:, cells == cell]
            n = panel.shape[1]
            indices = rng.integers(n, size=(draws, n))
            sampled.append(panel[:, indices].mean(axis=2).T)
        per_seed = np.mean([d[:, cells == c].mean(axis=1) for c in SHIFTS], axis=0)
        layout = np.mean(sampled, axis=0)
        expected = {
            "ci95": layout.mean(axis=1),
            "crossed95": (layout * weights).mean(axis=1),
            "seed95": (per_seed * weights).mean(axis=1),
        }
        for key, distribution in expected.items():
            np.testing.assert_allclose(result[key], np.quantile(distribution, [.025, .975]),
                                       rtol=0, atol=1e-14)

    def test_compression_preserves_multiplicity_and_sign(self):
        cells = np.repeat(SHIFTS, [64, 1, 1])
        d = np.array([[1] * 16 + [-1] * 48 + [0, 0]] * 3)
        result = contrast(d > 0, d < 0, cells, 787, 932)
        self.assertEqual(result, contrast(d > 0, d < 0, cells, 787, 932))
        rng = np.random.default_rng(np.random.SeedSequence(932).spawn(4)[1])
        counts = rng.multinomial(64, [.25, .75], size=787)
        expected = np.quantile((counts[:, 0] - counts[:, 1]) / 192, [.025, .975])
        np.testing.assert_allclose(result["ci95"], expected)
        self.assertEqual(result["gain"], -1/6)
        self.assertEqual(result["losses"], 3)
        reverse = contrast(d < 0, d > 0, cells, 787, 932)
        for key in ("ci95", "seed95", "crossed95"):
            np.testing.assert_allclose(reverse[key], -np.array(result[key])[::-1])

    def test_ties_at_fractional_boundaries(self):
        cells = np.repeat(SHIFTS, [10, 5, 10])
        d = np.zeros((3, len(cells)), dtype=np.int8)
        d[:, 0] = d[:, 10] = 1
        d[:, 15:18] = -1
        result = contrast(d > 0, d < 0, cells, 501, 13)
        self.assertEqual(result["ties"], 3)
        self.assertEqual(result["seed95"], [0, 0])

    def test_invalid_input(self):
        x = np.zeros((2, 3), dtype=bool)
        for args in ((x, x[:, :2], SHIFTS, 1, 1), (x[:1], x[:1], SHIFTS, 1, 1),
                     (x[0], x[0], SHIFTS, 1, 1), (x.astype(int), x, SHIFTS, 1, 1),
                     (x, x.astype(float), SHIFTS, 1, 1), (x, x, SHIFTS[:2], 1, 1),
                     (x, x, ["chain", "interrupt", "id"], 1, 1),
                     (x, x, ["chain", "interrupt", "typo"], 1, 1),
                     (x, x, SHIFTS, 0, 1), (x, x, SHIFTS, 1, -1),
                     (x, x, SHIFTS, True, 1), (x, x, SHIFTS, 2, 0.5)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                contrast(*args)
