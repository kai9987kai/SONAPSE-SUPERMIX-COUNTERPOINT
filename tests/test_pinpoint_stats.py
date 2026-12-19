import json
from math import comb, fsum
import unittest

import numpy as np

from pinpoint.stats import PRIMARY, contrast, gate


def comparison(wins, losses, n=512):
    return dict(wins=wins, losses=losses, ties=n-wins-losses,
                per_seed=[.5]*wins + [-.1]*losses + [0]*(n-wins-losses),
                by_cell=dict.fromkeys(PRIMARY, .1), crossed95=[.001, .2])


class PinpointStatsTest(unittest.TestCase):
    def test_coverage_and_win_share_boundaries(self):
        self.assertFalse(gate(comparison(51, 0))["consistent"])
        self.assertTrue(gate(comparison(52, 0))["consistent"])
        self.assertFalse(gate(comparison(41, 11))["consistent"])
        result = gate(comparison(44, 11))
        self.assertEqual(result["win_share"], .8)
        self.assertTrue(result["consistent"])
        self.assertFalse(result["strict"])
        self.assertEqual(result["informative"], 55)
        for wins in (409, 410):
            self.assertEqual(gate(comparison(wins, 0))["strict"], wins >= 410)
        # The original criterion may pass even when too many seeds lose.
        self.assertTrue(gate(comparison(410, 102))["strict"])
        self.assertFalse(gate(comparison(410, 102))["consistent"])

    def test_exact_binomial_endpoints(self):
        for losses in (17, 18):
            result = gate(comparison(80, losses))
            self.assertEqual(result["consistent"], losses == 17)
            low, upper = result["win_lower95"], result["loss_upper95"]
            n = 80 + losses
            self.assertAlmostEqual(fsum(comb(n, k)*low**k*(1-low)**(n-k)
                                        for k in range(80, n+1)), .05, places=12)
            self.assertAlmostEqual(fsum(comb(512, k)*upper**k*(1-upper)**(512-k)
                                        for k in range(losses+1)), .05, places=12)
        self.assertAlmostEqual(gate(comparison(512, 0))["win_lower95"], .05**(1/512))
        self.assertEqual(gate(comparison(0, 512))["loss_upper95"], 1)
        self.assertEqual(gate(comparison(0, 512))["win_lower95"], 0)

    def test_no_discordances_or_weak_evidence(self):
        none = gate(comparison(0, 0))
        self.assertEqual(none["informative"], 0)
        self.assertIsNone(none["win_share"])
        self.assertIsNone(none["win_lower95"])
        self.assertFalse(none["consistent"] or none["strict"])
        self.assertAlmostEqual(none["loss_upper95"], 1-.05**(1/512))
        self.assertFalse(gate(comparison(1, 0, 5))["consistent"])
        for key in ("consistent", "strict"):
            r = comparison(512, 0)
            r["crossed95"][0] = 0
            self.assertFalse(gate(r)[key])
            r = comparison(512, 0)
            r["by_cell"][PRIMARY[-1]] = 0
            self.assertFalse(gate(r)[key])
        with self.assertRaises(ValueError):
            gate(dict(comparison(99, 0), wins=100))

    def test_primary_only_and_crossed_pairing(self):
        self.assertEqual(tuple(PRIMARY), ("braid", "burst", "latch", "partial"))
        cells = np.repeat([*PRIMARY, "masked", "id"], [2, 1, 2, 1, 1, 1])
        delta = np.array([[1, -1, 0, 0, 0, 0, -1, 1], [-1, 1, 0, 0, 0, 0, -1, 1]])
        result = contrast(delta > 0, delta < 0, cells, 2000, 731)
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        self.assertEqual(result["targeted"], .125)
        self.assertEqual(result["baseline"], .125)
        self.assertEqual(result["by_cell"]["masked"], -1)
        self.assertEqual(result["ci95"], [0, 0])
        self.assertEqual(result["seed95"], [0, 0])
        self.assertEqual(result["crossed95"], [-.25, .25])
        self.assertEqual(result["leave_one_out"], [0, 0])
        self.assertEqual(result["ties"], 2)
        self.assertEqual(result["only_targeted"], 2)
        self.assertEqual(result["only_baseline"], 2)
        self.assertFalse(gate(result)["consistent"])

    def test_validation_and_reproduction(self):
        cells = np.repeat(PRIMARY, 32)
        x = np.ones((5, len(cells)), bool)
        a = contrast(x, ~x, cells, 510, 38)
        self.assertEqual(a, contrast(x, ~x, cells, 510, 38))
        self.assertEqual(a["gain"], 1)
        self.assertEqual(a["crossed95"], [1, 1])
        self.assertTrue(gate(a)["strict"])
        for args in ((x.astype(int), x, cells, 1, 0), (x, x[:-1], cells, 1, 0),
                     (x, x, ["id"]*len(cells), 1, 0), (x, x, cells, 0, 0)):
            with self.assertRaises(ValueError):
                contrast(*args)
