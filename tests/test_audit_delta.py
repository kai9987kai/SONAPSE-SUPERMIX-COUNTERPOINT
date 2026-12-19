"""Small local fixtures for the independent V9 audit."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import BytesIO, StringIO
import unittest

import numpy as np

from challenge import domain
from counterpoint.export import encode
from delta import campaign, cohort, replay, stats
from tools import audit_delta as audit
from tools.audit_v2 import truth


def fixture(seed, panel, binding=None):
    """Fit on the device side using the independent answer function."""
    binding = binding or audit.schedule(seed, panel)[0]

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


class DeltaAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predictor = audit.Predictor()
        cls.seed = 9003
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

    def test_scheduled_windows(self):
        _, _, free = audit.schedule(self.seed, "tile")
        guard = [q for q in free[0] if q[2] == 2 and q[0] >= 9]
        registers = [q for q in free[0] if q[2] < 2]
        for name in audit.DRAWINGS:
            log, costs, _ = self.fixtures[name]
            _, _, menus = audit.schedule(self.seed, name)
            slots = (2, 3) if name == "blackout" else (1, 3)
            for k, menu in enumerate(menus):
                test = registers if name == "blackout" else guard
                self.assertEqual(list(menu), test if k in slots else list(free[0]))
            for k in slots:
                forged = deepcopy(log)
                order = forged["arms"]["targeted"]["order"]
                order[k] = list(next(q for q in free[0] if q not in menus[k] and
                                     list(q) not in order))
                with self.assertRaisesRegex(ValueError, "outside window"):
                    audit.questions(self.seed, name, forged, costs, set(), self.predictor)

    def test_simulated_deployments_on_all_four_mounts(self):
        p = self.predictor
        for name in audit.STRUCTURED:
            _, _, windows = audit.schedule(self.seed, name)
            menus = [p.menu(window) for window in windows[:4]]
            bindings = list(audit.possibilities(name, audit.layout(self.seed, name)))
            support = sum(p.wirings[binding] for binding in bindings)
            local = p.deployments(self.seed, support, menus, windows)
            planned = p.deployments(self.seed, support, menus, windows, local)
            for binding in bindings:
                _, _, tables = fixture(self.seed, name, binding)
                device = p.wirings[binding]
                for b in (1, 2):
                    for arm, plan in (("targeted", planned), ("local", local)):
                        idx = plan[device][b].bit_length()-1
                        self.assertEqual(tables[b, arm], p.table(idx, binding))

    def test_rank_constraints_and_priorities(self):
        p = self.predictor
        truth = p.wirings[tuple(range(9))]
        low, other = [x for x in p.keys if p.rank(truth, x) == 0][:2]
        middle = next(x for x in p.keys if p.rank(truth, x) == 1)
        high = next(x for x in p.keys if p.rank(truth, x) == 2)
        self.assertEqual(p.rank(truth, truth), 3)
        for b in (1, 2):
            self.assertLess(p.credit(truth, truth, high, b), 0)
            self.assertLess(p.credit(truth, low, other, b), 0)
            self.assertLess(p.credit(truth, high, middle, b), 0)
            self.assertEqual(p.credit(truth, high, high, b), 0)
        self.assertGreater(p.credit(truth, low, middle, 1), 4*p.credit(truth, low, truth, 2))
        self.assertGreater(p.credit(truth, low, truth, 2), 4*p.credit(truth, low, high, 2))

    def test_partial_improvement_then_repair(self):
        log, costs, _ = self.fixtures["pulse"]
        ranks = {}
        audit.questions(self.seed, "pulse", log, costs, set(), self.predictor, ranks)
        self.assertEqual(ranks, {(1, "local"): 0, (1, "targeted"): 1,
                                 (2, "local"): 0, (2, "targeted"): 3})
        # Both policies buy legal labels. Replacing either transcript with the
        # other would still compile, but no longer executes its stated plan.
        for a, b in (("local", "targeted"), ("targeted", "local")):
            forged = deepcopy(log)
            forged["arms"][a] = forged["arms"][b]
            with self.assertRaisesRegex(ValueError, "wrong split or tie order"):
                audit.questions(self.seed, "pulse", forged, costs, set(), self.predictor)

    def test_cohort_order_and_orientation(self):
        groups = cohort.generate("locked", -7912, 32)
        for cell in audit.PRIMARY:
            block = [g for g in groups if g["cell"] == cell]
            key = "unknown" if cell == "phantom" else cell
            pairs = audit.dataset([dict(g, cell=key) for g in block], 32, (key,), set())
            audit.inspect_pairs(cell, block, pairs)
            pairs[1][1].reverse()
            with self.assertRaisesRegex(ValueError, "orientation"):
                audit.inspect_pairs(cell, block, pairs)
            pairs[1][1].reverse()
            block[2]["delay"] = 8
            with self.assertRaisesRegex(ValueError, "delay schedule"):
                audit.inspect_pairs(cell, block, pairs)

    def test_drawing_and_hidden_mount(self):
        for panel in audit.STRUCTURED:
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
        self.assertEqual(audit.exact_change(registry, dict(targeted=1, local=1), "a"), "unchanged")
        self.assertEqual(audit.exact_change(registry, dict(targeted=0, local=1), "b"), "repaired")
        with self.assertRaisesRegex(ValueError, "lost exact Local"):
            audit.exact_change(registry, dict(targeted=1, local=0), "c")
        self.assertEqual(audit.exact_change(registry, dict(targeted=1, local=0), "d", False),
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

    def test_independent_bootstrap_reconstruction(self):
        # Include dense, repeated, exactly tied and differently paired rows.
        rng = np.random.default_rng(9012)
        draws, seed = 523, 414123
        n, seeds = 256, 57
        cases = np.concatenate([rng.integers(2, size=(12, n), dtype=np.int8),
                                np.tile(rng.integers(2, size=(12, 8)), (1, n//8)),
                                np.zeros((12, n), dtype=int),
                                np.tile(rng.integers(2, size=(12, 4)), (1, n//4))], axis=1)
        flags = np.packbits(cases, axis=1)
        intervals = audit.Intervals(flags, n, seeds, draws, seed)
        cells = np.repeat(audit.PRIMARY, n)
        target = rng.integers(len(flags), size=seeds)
        for peer in (target, target[::-1], target//2, target % 3):
            expected = stats.compare(flags, target, peer, cells, draws, seed)
            actual = intervals.bounds(list(zip(target, peer)))
            self.assertEqual(set(actual), {"seed95", "ci95", "crossed95"})
            for key, limits in actual.items():
                np.testing.assert_allclose(limits, expected[key], rtol=0, atol=1e-13)

    def test_decisions_depend_on_recomputed_intervals(self):
        # Perfect versus imperfect table on a small synthetic cohort. Use
        # arbitrary paired outcomes to make the two focal policies distinct.
        n, seeds, draws = 32, 64, 271
        cells = np.repeat(audit.CELLS, n)
        good = np.ones((len(cells),), dtype=np.int8)
        rows = np.stack((good, good.copy()))
        rows[1, ::4] = 0
        flags = np.packbits(rows, axis=1)
        counts = rows.reshape(2, len(audit.CELLS), n).sum(axis=2)
        bits = np.packbits(rows[:, -n*len(audit.PRIMARY):], axis=1)
        cfg = dict(primary=1, focal=[1, 2], bootstrap=draws, bootstrap_seed=9012,
                   panels={"pulse": {"arms": audit.ARMS}},
                   gate=dict(gain=.1, absolute=.9, loss=.02, bytes=512))
        ids = {str(i): {b: {arm: int(arm != "targeted") for arm in audit.ARMS}
                       for b in audit.FOCAL} for i in range(seeds)}
        with redirect_stdout(StringIO()):
            report, saved = campaign.assess(cfg, "pulse", "local", ids, flags,
                                            [dict(witness=[]), dict(witness=[9])], cells)
        intervals = audit.Intervals(bits, n, seeds, draws, cfg["bootstrap_seed"])

        def check():
            return audit.decision("pulse", ids, list(ids), "local", counts, bits,
                                  np.array([True, False]), n, report, saved, intervals)

        self.assertTrue(check()["promotion"])
        saved["strict"] = False
        with self.assertRaisesRegex(ValueError, "strict mismatch"):
            check()
        saved["strict"] = True
        report["1"]["local"]["crossed95"][0] += .01
        with self.assertRaisesRegex(ValueError, "crossed95 mismatch"):
            check()

    def test_gate_binding_to_new_families(self):
        def result(w, lost=0, family=None):
            cells = dict.fromkeys(audit.CELLS, .3)
            if family:
                cells[family] = 0
            return audit.gate(dict(wins=w, ties=3072-w-lost, losses=lost,
                                   by_cell=cells, crossed95=[.1, .4]))
        self.assertIsNone(result(0)["win_lower95"])
        self.assertFalse(result(307)["consistent"])
        self.assertTrue(result(308)["consistent"])
        self.assertFalse(result(2457)["strict"])
        self.assertTrue(result(2458)["strict"])
        self.assertFalse(result(2500, 153)["consistent"])
        self.assertTrue(result(2458, family="orbit")["strict"])
        for cell in audit.PRIMARY:
            self.assertFalse(result(2458, family=cell)["consistent"])
