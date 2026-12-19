"""Small local fixtures for the independent V7 audit."""
from copy import deepcopy
from io import BytesIO
import unittest

import numpy as np

from challenge import domain
from counterpoint.export import encode
from horizon import replay as v6
from prism import cohort, replay
from tools import audit_prism as audit
from tools.audit_v2 import truth


def fixture(seed, panel):
    """Fit on the device side using the independent answer function."""
    binding = audit.schedule(seed, panel)[0]

    def device(q):
        s, e, j = q
        return truth(audit.WORDS[s, binding[e], j])[-1]

    results, log = replay.fit(lambda w: truth(list(w))[-1], device, seed,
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


class PrismAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predictor = audit.Predictor()
        cls.seed = 7011
        cls.fixtures = {p: fixture(cls.seed, p) for p in audit.PANELS}

    def test_all_panels_and_controllers(self):
        self.assertEqual(self.predictor.all.bit_count(), 840)
        for panel, (log, costs, expected) in self.fixtures.items():
            with self.subTest(panel=panel):
                tables = audit.questions(self.seed, panel, log, costs, set(), self.predictor)
                self.assertEqual(tables, expected)

    def test_original_v6_choices_in_each_window(self):
        sig = tuple(map(tuple, audit.prior.SIG))
        lib = v6.library(sig, False)
        rules, programs = lib[:2]
        tree = {edge: dict(enumerate(sig[i])) for edge, i in audit.prior.STABLE.items()}
        for panel, (log, _, _) in self.fixtures.items():
            _, shared, windows = audit.schedule(self.seed, panel)
            start = v6.consistent(sig, tree)
            for (s, e, j), (_, y) in zip(shared, log["common"][72:], strict=True):
                start[e] &= rules[:, s, j] == y
            for name in ("peak", "entropy"):
                with self.subTest(panel=panel, arm=name):
                    arm = log["arms"][name]
                    valid, used = start.copy(), set()
                    for i, window in enumerate(windows):
                        menu = [q for q in window if q not in used]
                        ids = np.flatnonzero(valid[np.arange(9), programs].all(1))
                        q = v6.choose(name, menu, valid, sig, lib, ids, i+1, (0, 0))
                        self.assertEqual(list(q), arm["order"][i])
                        used.add(q)
                        s, e, j = q
                        valid[e] &= rules[:, s, j] == arm["labels"][i][1]

    def test_eligibility_and_repeated_queries(self):
        log, costs, _ = self.fixtures["scan"]
        _, _, scan = audit.schedule(self.seed, "scan")
        _, _, free = audit.schedule(self.seed, "open")
        self.assertLess(len(scan[0]), len(free[0]))
        self.assertEqual(scan[1], free[1])
        self.assertTrue(set(scan[1]).isdisjoint(scan[3]))
        for tick in (0, 1):
            forged = deepcopy(log)
            order = forged["arms"]["targeted"]["order"]
            outside = next(q for q in free[0] if q not in scan[tick] and list(q) not in order)
            order[tick] = list(outside)
            with self.assertRaisesRegex(ValueError, "outside window"):
                audit.questions(self.seed, "scan", forged, costs, set(), self.predictor)
        forged = deepcopy(log)
        order = forged["arms"]["targeted"]["order"]
        order[6] = order[4]
        with self.assertRaisesRegex(ValueError, "repeated purchase"):
            audit.questions(self.seed, "scan", forged, costs, set(), self.predictor)

    def test_wrong_rank_or_tie_order(self):
        log, costs, _ = self.fixtures["cold"]
        binding, _, windows = audit.schedule(self.seed, "cold")
        predictor = self.predictor
        # Substitute another admissible first question with a valid reply.
        # Reject both a strictly worse split and the wrong equally ranked one.
        for name in ("peak", "entropy"):
            scores, best = predictor.collisions(predictor.all)[name]
            for tied in (True, False):
                forged = deepcopy(log)
                arm = forged["arms"][name]
                other = next(q for q in windows[0] if list(q) not in arm["order"] and
                             (scores[predictor.index[q]] == best) == tied)
                arm["order"][0] = list(other)
                arm["labels"][0] = audit.replies([other], binding, set())[0]
                with self.assertRaisesRegex(ValueError, "wrong split or tie order"):
                    audit.questions(self.seed, "cold", forged, costs, set(), predictor)

    def test_corrupt_evidence(self):
        log, costs, _ = self.fixtures["shuffled"]
        forged = deepcopy(log)
        forged["bindings"] = list(range(9))
        with self.assertRaisesRegex(ValueError, "device binding"):
            audit.questions(self.seed, "shuffled", forged, costs, set(), self.predictor)
        forged = deepcopy(log)
        forged["arms"]["peak"]["remaining"][3] += 1
        with self.assertRaisesRegex(ValueError, "candidate counts"):
            audit.questions(self.seed, "shuffled", forged, costs, set(), self.predictor)
        changed = deepcopy(costs)
        changed["2"]["random"]["ticks"] += 1
        with self.assertRaisesRegex(ValueError, "charges"):
            audit.questions(self.seed, "shuffled", log, changed, set(), self.predictor)

    def test_exact_change(self):
        good = encode(domain.table())
        bad = next(t for _, _, tables in self.fixtures.values() for t in tables.values()
                   if audit.product(audit.decode(t))[1])
        products = []
        for table in (good, bad):
            visited, witness = audit.product(audit.decode(table))
            products.append(dict(visited=visited, witness=witness))
        registry = audit.Registry(good+bad, products)
        self.assertEqual(audit.exact_change(registry, dict(targeted=1, peak=1), "a"), "unchanged")
        self.assertEqual(audit.exact_change(registry, dict(targeted=0, peak=1), "b"), "repaired")
        with self.assertRaisesRegex(ValueError, "without exact recovery"):
            audit.exact_change(registry, dict(targeted=1, peak=0), "c")

    def test_tick_level_replay_and_corruption(self):
        groups = cohort.generate("locked", -741, 32)
        locked = audit.Locked(groups, 32, set())
        batch = cohort.Batch(groups)
        raw, scores, tables = bytearray(), [], []
        for rows in (domain.table(), audit.decode(self.fixtures["cold"][2][1, "random"])):
            counts, records = batch.score(rows)
            raw.extend(records.tobytes())
            scores.append(counts)
            tables.append(encode(rows))
        counts, bits = audit.archive(BytesIO(raw), locked, scores, tables)
        self.assertTrue((counts[0] == 32).all())
        result = audit.estimates([(0, 1), (0, 1), (1, 0), (0, 0)], counts, bits,
                                 np.array([True, False]), 32)
        self.assertEqual(result["only_targeted"], 2*result["only_baseline"])
        self.assertEqual(result["exact_counts"], dict(wins=2, ties=1, losses=1))
        corrupt = bytearray(raw)
        corrupt[1] = 0
        for invalid in (raw[:-1], raw+b"X", corrupt):
            with self.assertRaises(ValueError):
                audit.archive(BytesIO(invalid), locked, scores, tables)
        scores[0]["occlusion"]["tick_correct"] -= 1
        with self.assertRaisesRegex(ValueError, "wrong counts"):
            audit.archive(BytesIO(raw), locked, scores, tables)

    def test_gate_boundary(self):
        def outcome(w, losses=0):
            return audit.gate(dict(wins=w, losses=losses, ties=2048-w-losses,
                                   by_cell=dict.fromkeys(audit.PRIMARY, .2),
                                   crossed95=[.01, .3]))
        self.assertIsNone(outcome(0)["win_lower95"])
        self.assertFalse(outcome(204)["consistent"])
        self.assertTrue(outcome(205)["consistent"])
        self.assertFalse(outcome(1638)["strict"])
        self.assertTrue(outcome(1639)["strict"])
        self.assertFalse(outcome(1920, 128)["consistent"])
        self.assertAlmostEqual(outcome(2048)["win_lower95"], .05**(1/2048))
