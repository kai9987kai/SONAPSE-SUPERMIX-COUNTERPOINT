"""Small local fixtures for the independent V10 audit."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import BytesIO, StringIO
import unittest

import numpy as np

from challenge import domain
from counterpoint.export import encode
from balance import campaign, cohort, replay, stats
from tools import audit_balance as audit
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


class BalanceAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predictor = audit.Predictor()
        cls.seed = 11003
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

    def test_simulated_deployments_on_all_four_mounts(self):
        p = self.predictor
        for name in audit.STRUCTURED:
            _, _, windows = audit.schedule(self.seed, name)
            menus = [p.menu(window) for window in windows[:4]]
            bindings = list(audit.possibilities(name, audit.layout(self.seed, name)))
            support = sum(p.wirings[binding] for binding in bindings)
            local = p.deployments(self.seed, support, menus, windows)
            guarded = p.deployments(self.seed, support, menus, windows, local)
            planned = p.balanced(self.seed,support,menus,windows,local)
            for binding in bindings:
                _, _, tables = fixture(self.seed, name, binding)
                device = p.wirings[binding]
                for b in (1, 2):
                    for arm, plan in (("targeted", planned), ("local", local), ("guarded",guarded)):
                        idx = plan[device][b].bit_length()-1
                        self.assertEqual(tables[b, arm], p.table(idx, binding))

    def test_cohort_order_and_orientation(self):
        groups = cohort.generate("locked", -7912, 32)
        for cell in audit.PRIMARY:
            block = [g for g in groups if g["cell"] == cell]
            key = "unknown" if cell == "blank" else cell
            pairs = audit.dataset([dict(g, cell=key) for g in block], 32, (key,), set())
            audit.inspect_jobs(cell, block, pairs,set())
            pairs[1][1].reverse()
            with self.assertRaisesRegex(ValueError, "orientation"):
                audit.inspect_jobs(cell, block, pairs,set())
            pairs[1][1].reverse()
            block[2]["delay"] = 8
            with self.assertRaisesRegex(ValueError, "delay schedule"):
                audit.inspect_jobs(cell, block, pairs,set())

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
        result = audit.estimates([(0, 1), (0, 1), (1, 0), (0, 0)], counts, bits[0],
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
                                            [dict(witness=[]), dict(witness=[9])], cells,None,audit.PRIMARY)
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
            return audit.gate(dict(wins=w, ties=4096-w-lost, losses=lost,
                                   by_cell=cells, crossed95=[.1, .4]))
        self.assertIsNone(result(0)["win_lower95"])
        self.assertFalse(result(409)["consistent"])
        self.assertTrue(result(410)["consistent"])
        self.assertFalse(result(3276)["strict"])
        self.assertTrue(result(3277)["strict"])
        self.assertFalse(result(3500, 204)["consistent"])
        self.assertTrue(result(3277, family="orbit")["strict"])
        for cell in audit.PRIMARY:
            self.assertFalse(result(3277, family=cell)["consistent"])



    def test_second_job_offsets(self):
        from tools.balance_export import Cases
        from tools.native_balance import compare
        import gzip
        from pathlib import Path
        from tempfile import TemporaryDirectory
        # One failed terminal question at the last representable offset,
        # followed by a perfectly answered second member.
        w = bytes([8]*254+[9])
        rows = domain.table()
        rows[0][9] = (0,1)
        table = encode(rows)
        events = np.array([12,*w,12,*([8]*255)],np.uint8)
        record = bytes([1,254,0,255])
        target = np.zeros(len(events),np.uint8)
        target[255] = 3
        stream = bytearray(2*len(events))
        stream[511] = 1
        compare(stream,table,events,target,np.array([1,257]),np.array([256,512]),record)
        with TemporaryDirectory() as root:
            c = Cases.__new__(Cases)
            c.groups,c.records,c.tables,c.root = [None],{},[table],Path(root)
            (c.root/"cases.gz").write_bytes(gzip.compress(record))
            c.load([0])
            self.assertEqual(c.records[0].tolist(),[[[1,254],[0,-1]]])
