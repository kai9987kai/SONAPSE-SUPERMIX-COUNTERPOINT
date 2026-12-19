"""Independent V6 audit checks on small private fixtures."""
from copy import deepcopy
from io import BytesIO
import unittest

import numpy as np

from counterpoint.export import encode
from horizon import replay
from tools import audit_horizon as audit


def fixture(seed, panel):
    """Fit on the device side using the independent answer function."""
    binding = audit.schedule(seed, panel)[0]

    def device(q):
        s, e, j = q
        return audit.truth(audit.WORDS[s, binding[e], j])[-1]

    results, log = replay.fit(lambda w: audit.truth(list(w))[-1], device, seed,
                              audit.BUDGETS, panel)
    log["bindings"] = list(binding)
    costs, expected = {}, {}
    order = [binding.index(e) for e in range(9)] + [9, 10, 11, 12]
    for b, by_arm in results.items():
        costs[str(b)] = {}
        for arm, rows in by_arm.items():
            expected[b, arm] = encode([[row[e] for e in order] for row in rows])
            calls = [bytes(w) for w, _ in log["common"] + log["arms"][arm]["labels"][:2*b]]
            costs[str(b)][arm] = dict(labels=len(calls), unique=len(set(calls)),
                                      ticks=sum(map(len, calls)))
    return log, costs, expected


def mini_panel():
    """Synthetic twins with distinct leading delays and 120–127 ticks per member."""
    groups = []
    for i, cell in enumerate(audit.CELLS):
        second = 8 if cell in ("unknown", "partial", "vacancy") else 1
        words = [[8]*(100+i) + [cue] + [8]*8 + [9] for cue in (0, second)]
        groups.append(dict(cell=cell, index=0, delay=8, words=words))
    return audit.Locked(groups, 1, set())


class HorizonAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predictor = audit.Predictor()
        cls.seed = 6011
        cls.fixtures = {p: fixture(cls.seed, p) for p in audit.PANELS}

    def test_independent_prior_and_tie_order(self):
        sig = tuple(map(tuple, audit.SIG))
        for historical, mask in ((False, self.predictor.all), (True, self.predictor.anchored)):
            rules, assignments, weights = replay.library(sig, historical)[:3]
            order = [i for i in range(len(self.predictor.programs)) if (1 << i) & mask]
            independent = [self.predictor.programs[i] for i in order]
            successors = np.asarray(self.predictor.maps)[independent, :]
            predicted = np.asarray(audit.SIG)[successors]
            np.testing.assert_array_equal(predicted, rules[assignments])
            expected = [next(w for w, group in self.predictor.weights.items() if group & (1 << i))
                        for i in order]
            np.testing.assert_array_equal(expected, weights)

    def test_all_shared_map_models(self):
        self.assertEqual(self.predictor.all.bit_count(), 840)
        self.assertEqual(self.predictor.anchored.bit_count(), 120)
        for panel, (log, costs, expected) in self.fixtures.items():
            with self.subTest(panel=panel):
                tables = audit.questions(self.seed, panel, log, costs, set(), self.predictor)
                self.assertEqual(tables, expected)

    def test_transcript_binding_and_remaining_counts(self):
        log, costs, _ = self.fixtures["shuffled"]
        forged = deepcopy(log)
        forged["bindings"] = list(range(9))
        with self.assertRaisesRegex(ValueError, "device binding"):
            audit.questions(self.seed, "shuffled", forged, costs, set(), self.predictor)
        forged = deepcopy(log)
        forged["arms"]["targeted"]["remaining"][1] += 1
        with self.assertRaisesRegex(ValueError, "candidate counts"):
            audit.questions(self.seed, "shuffled", forged, costs, set(), self.predictor)
        forged = deepcopy(log)
        forged["arms"]["previous"]["labels"][1][1] = 0
        with self.assertRaisesRegex(ValueError, "paid labels"):
            audit.questions(self.seed, "shuffled", forged, costs, set(), self.predictor)
        changed = deepcopy(costs)
        changed["2"]["random"]["labels"] -= 1
        with self.assertRaisesRegex(ValueError, "charges"):
            audit.questions(self.seed, "shuffled", log, changed, set(), self.predictor)

    def test_nonmaximal_entropy_split(self):
        log, costs, _ = self.fixtures["cold"]
        forged = deepcopy(log)
        # Replace the first probe by an eligible but constant partition.
        arm = forged["arms"]["entropy"]
        binding, _, menu = audit.schedule(self.seed, "cold")
        key = next(k for k in menu if self.predictor.all in self.predictor.votes[k]
                   and list(k) not in arm["order"])
        arm["order"][0] = list(key)
        arm["labels"][0] = audit.replies([key], binding, set())[0]
        with self.assertRaisesRegex(ValueError, "weighted Gini"):
            audit.questions(self.seed, "cold", forged, costs, set(), self.predictor)

    def test_registry_exact_controller_bytes(self):
        table = self.fixtures["cold"][2][1, "targeted"]
        visited, witness = audit.product(audit.decode(table))
        registry = audit.Registry(table, [dict(visited=visited, witness=witness)])
        registry.bind(0, table, table)
        with self.assertRaisesRegex(ValueError, "common predictor"):
            registry.bind(0, table, table[:-1] + b"\x01")
        with self.assertRaisesRegex(ValueError, "product mismatch"):
            audit.Registry(table, [dict(visited=visited+1, witness=witness)])

    def test_case_archive_and_repeated_slots(self):
        panel = mini_panel()
        answers = panel.labels
        self.assertEqual(int((answers == 3).sum()), 3)
        first = np.full_like(answers, -1)
        raw, scores = bytearray(), []
        for i in range(2):
            if i:
                first[-1, 0] = 2
            raw.extend(np.stack((answers, first), axis=2).tobytes())
            scores.append(panel.summary(answers, first, (first >= 0).astype(int))[0])
        counts, bits = audit.archive(BytesIO(raw), panel, scores)
        self.assertEqual(bits.shape, (2, 1))
        slots = [(0, 1), (0, 1), (1, 0), (0, 0)]
        result = audit.estimates(slots, counts, bits, np.array([True, False]), 1)
        self.assertEqual(result["per_seed"], [.25, .25, -.25, 0])
        self.assertEqual(result["gain"], .0625)
        self.assertEqual(result["exact_counts"], dict(wins=2, ties=1, losses=1))
        self.assertEqual(result["only_targeted"], 2)
        self.assertEqual(result["only_baseline"], 1)
        for invalid in (raw[:-1], raw+b"X"):
            with self.assertRaises(ValueError):
                audit.archive(BytesIO(invalid), panel, scores)
        scores[0]["vacancy"]["complete"] = 0
        with self.assertRaisesRegex(ValueError, "wrong counts"):
            audit.archive(BytesIO(raw), panel, scores)

    def test_bounds_and_gate(self):
        def outcome(w, losses=0):
            return audit.gate(dict(wins=w, losses=losses, ties=1024-w-losses,
                                   by_cell=dict.fromkeys(audit.PRIMARY, .2),
                                   crossed95=[.01, .3]))
        self.assertIsNone(outcome(0)["win_lower95"])
        self.assertFalse(outcome(102)["consistent"])
        self.assertTrue(outcome(103)["consistent"])
        self.assertFalse(outcome(819)["strict"])
        self.assertTrue(outcome(820)["strict"])
        self.assertFalse(outcome(960, 64)["consistent"])
        self.assertAlmostEqual(outcome(1024)["win_lower95"], .05**(1/1024))
        self.assertEqual(outcome(0, 1024)["loss_upper95"], 1.)
