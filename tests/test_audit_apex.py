"""Small local fixtures for the independent V8 audit."""
from copy import deepcopy
from io import BytesIO
import unittest

import numpy as np

from challenge import domain
from counterpoint.export import encode
from apex import cohort, replay
from tools import audit_apex as audit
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


class ApexAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predictor = audit.Predictor()
        cls.seed = 8011
        cls.fixtures = {p: fixture(cls.seed, p) for p in audit.PANELS}

    def test_all_panels_and_controllers(self):
        self.assertEqual(self.predictor.all.bit_count(), 840)
        for panel, (log, costs, expected) in self.fixtures.items():
            with self.subTest(panel=panel):
                tables = audit.questions(self.seed, panel, log, costs, set(), self.predictor)
                self.assertEqual(tables, expected)

    def test_legal_wrong_ties_and_offers(self):
        log, costs, _ = self.fixtures["ring"]
        binding, _, windows = audit.schedule(self.seed, "ring")
        # Keep partition, menu and labels legitimate. An untied eligibility
        # test alone would accept the substitution.
        for name in audit.ARMS:
            with self.subTest(arm=name):
                forged = deepcopy(log)
                arm = forged["arms"][name]
                ix = self.predictor.index
                first = tuple(arm["order"][0])
                other = next(q for q in windows[0] if list(q) not in arm["order"] and
                             ix[q] == ix[first])
                arm["order"][0] = list(other)
                arm["labels"][0] = audit.replies([other], binding, set())[0]
                with self.assertRaisesRegex(ValueError, "wrong split or tie order"):
                    audit.questions(self.seed, "ring", forged, costs, set(), self.predictor)

    def test_singleton_fallback(self):
        for panel, (log, costs, _) in self.fixtures.items():
            data = log["arms"]["myopic"]
            if 1 in data["remaining"][:-1]:
                break
        else:
            self.fail("fixture did not exercise the single-candidate fallback")
        step = data["remaining"].index(1)
        forged = deepcopy(log)
        binding, _, windows = audit.schedule(self.seed, panel)
        other = next(q for q in windows[step] if list(q) not in data["order"])
        arm = forged["arms"]["myopic"]
        arm["order"][step] = list(other)
        arm["labels"][step] = audit.replies([other], binding, set())[0]
        with self.assertRaisesRegex(ValueError, "wrong split or tie order"):
            audit.questions(self.seed, panel, forged, costs, set(), self.predictor)

    def test_simulated_myopic(self):
        p = self.predictor
        expected = p.protections(self.seed)
        self.assertEqual(len(expected), 24)
        for name in (*audit.STRUCTURED, "cold"):
            log, _, tables = self.fixtures[name]
            key = tuple(log["bindings"])
            bit = p.wirings[key]
            for b in (1, 2):
                self.assertEqual(tables[b, "myopic"], p.table(expected[bit][b].bit_length()-1, key))

    def test_drawing_and_hidden_mount(self):
        for panel in ("ring", "tile", "paired", "stress"):
            log, costs, _ = self.fixtures[panel]
            forged = deepcopy(log)
            forged["layout"].reverse()
            with self.assertRaisesRegex(ValueError, "public layout"):
                audit.questions(self.seed, panel, forged, costs, set(), self.predictor)
            forged = deepcopy(log)
            key = forged["bindings"]
            key[4], key[5] = key[5], key[4]
            with self.assertRaisesRegex(ValueError, "device binding"):
                audit.questions(self.seed, panel, forged, costs, set(), self.predictor)

    def test_eligibility_and_repeated_queries(self):
        log, costs, _ = self.fixtures["scan"]
        _, _, scan = audit.schedule(self.seed, "scan")
        _, _, free = audit.schedule(self.seed, "open")
        self.assertLess(len(scan[0]), len(free[0]))
        self.assertEqual(scan[1], free[1])
        self.assertTrue(set(scan[1]).isdisjoint(scan[3]))
        for tick in (0, 1):
            forged = deepcopy(log)
            order = forged["arms"]["myopic"]["order"]
            outside = next(q for q in free[0] if q not in scan[tick] and list(q) not in order)
            order[tick] = list(outside)
            with self.assertRaisesRegex(ValueError, "outside window"):
                audit.questions(self.seed, "scan", forged, costs, set(), self.predictor)
        forged = deepcopy(log)
        order = forged["arms"]["myopic"]["order"]
        order[6] = order[4]
        with self.assertRaisesRegex(ValueError, "repeated purchase"):
            audit.questions(self.seed, "scan", forged, costs, set(), self.predictor)

    def test_corrupt_evidence(self):
        log, costs, _ = self.fixtures["shuffled"]
        forged = deepcopy(log)
        forged["bindings"][4] = 1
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
        self.assertEqual(audit.exact_change(registry, dict(targeted=1, myopic=1), "a"), "unchanged")
        self.assertEqual(audit.exact_change(registry, dict(targeted=0, myopic=1), "b"), "repaired")
        with self.assertRaisesRegex(ValueError, "without exact recovery"):
            audit.exact_change(registry, dict(targeted=1, myopic=0), "c")
        self.assertEqual(audit.exact_change(registry, dict(targeted=1, myopic=0), "d", False),
                         "lost_exact")

    def test_tick_level_replay_and_corruption(self):
        groups = cohort.generate("locked", -8741, 32)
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
        scores[0]["shadow"]["tick_correct"] -= 1
        with self.assertRaisesRegex(ValueError, "wrong counts"):
            audit.archive(BytesIO(raw), locked, scores, tables)

    def test_gate_binding_to_new_families(self):
        def result(w, lost=0, family=None):
            cells = dict.fromkeys(audit.CELLS, .3)
            if family:
                cells[family] = 0
            return audit.gate(dict(wins=w, ties=2560-w-lost, losses=lost,
                                   by_cell=cells, crossed95=[.1, .4]))
        self.assertIsNone(result(0)["win_lower95"])
        self.assertFalse(result(255)["consistent"])
        self.assertTrue(result(256)["consistent"])
        self.assertFalse(result(2047)["strict"])
        self.assertTrue(result(2048)["strict"])
        self.assertFalse(result(2100, 128)["consistent"])
        self.assertTrue(result(2048, family="orbit")["strict"])
        for cell in audit.PRIMARY:
            self.assertFalse(result(2048, family=cell)["consistent"])
