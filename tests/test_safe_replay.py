"""Bounded checks for the opt-in Local-preserving policy on synthetic devices."""
import unittest

from counterpoint.export import encode
from targeted_replay import fit_safe
from tools import audit_delta as audit


class ExactOnly(audit.Predictor):
    """Re-score all adaptive four-question trees without the V9 rank proxy."""
    def credit(self, device, local, proposed, checkpoint):
        if proposed not in (device, local):
            return -1
        return int(checkpoint == 2 and proposed == device)


class SafeReplayTest(unittest.TestCase):
    panels = ("pulse", "blackout", "duplex", "rotary", "ring", "tile", "paired")
    seeds = (-80211, -90322)

    @classmethod
    def setUpClass(cls):
        cls.p = ExactOnly()

    def run_device(self, seed, panel, binding, budgets):
        anchors, paid = [], []

        def anchor(word):
            value = audit.truth(list(word))[-1]
            anchors.append([list(word), value])
            return value

        def device(coord):
            self.assertEqual(len(anchors), 72)
            s, e, j = coord
            paid.append(tuple(coord))
            return audit.truth(audit.WORDS[s, binding[e], j])[-1]

        models, log = fit_safe(anchor, device, seed, budgets, panel, trusted_layout=True)
        self.assertEqual(anchors, audit.v8._common)
        self.assertEqual(log["common"], anchors)
        self.assertEqual(log["layout"], audit.layout(seed, panel))
        self.assertEqual(set(log["arms"]), {"targeted"})
        self.assertEqual(set(models), set(budgets))
        for row in models.values():
            self.assertEqual(set(row), {"targeted"})
        arm = log["arms"]["targeted"]
        self.assertEqual(len(paid), 2*max(budgets))
        self.assertEqual(len(set(paid)), len(paid))
        self.assertEqual(arm["order"], list(map(list, paid)))
        self.assertEqual(arm["labels"], audit.replies(paid, binding, set()))
        return models, arm

    def test_all_mounts_and_optimal_recovery(self):
        p = self.p
        repairs = 0
        for seed in self.seeds:
            for panel in self.panels:
                windows = audit.schedule(seed, panel)[2]
                menus = [p.menu(window) for window in windows[:4]]
                keys = list(audit.possibilities(panel, audit.layout(seed, panel)))
                support = sum(p.wirings[key] for key in keys)
                local = p.deployments(seed, support, menus, windows)
                future = tuple(tuple(sorted(menu)) for menu in menus)
                optimum = max(p.plan(p.top, tuple(local.values()), future))
                hits = 0
                for key in keys:
                    with self.subTest(seed=seed, panel=panel, device=key):
                        models, arm = self.run_device(seed, panel, key, [1, 2])
                        mask, seen = p.all, set()
                        candidates = list(p.fallback.base)
                        remaining = [mask.bit_count()]
                        order = [key.index(e) for e in range(9)] + [9, 10, 11, 12]
                        for k, item in enumerate(arm["order"]):
                            q = tuple(item)
                            self.assertIn(q, windows[k])
                            # The independent purchase rule breaks objective
                            # ties by leader and weighted collisions, then order.
                            expected = p.purchase(seed, "targeted", mask, candidates, k, menus,
                                                  windows, seen, support, local)
                            self.assertEqual(q, expected)
                            seen.add(q)
                            s, e, j = q
                            y = arm["labels"][k][1]
                            candidates[e] &= p.fallback.codes[s, j][y-1]
                            mask &= p.votes[q][y-1]
                            remaining.append(mask.bit_count())
                            if k % 2:
                                b = (k+1)//2
                                rows = models[b]["targeted"]
                                raw = encode([[row[i] for i in order] for row in rows])
                                self.assertEqual(raw, p.table(p.choose(mask), key))
                                base = p.table(local[p.wirings[key]][b].bit_length()-1, key)
                                exact = not audit.product(audit.decode(raw))[1]
                                self.assertTrue(raw == base or exact)
                                if b == 2:
                                    hits += exact
                                    repairs += raw != base
                        self.assertEqual(arm["remaining"], remaining)
                self.assertEqual(hits, optimum)
        self.assertGreater(repairs, 0)

    def test_budget_prefixes(self):
        seed = self.seeds[0]
        for panel in self.panels:
            key = next(audit.possibilities(panel, audit.layout(seed, panel)))
            full, path = self.run_device(seed, panel, key, [1, 2])
            for b in (1, 2):
                models, arm = self.run_device(seed, panel, key, [b])
                self.assertEqual(models[b], full[b])
                for name in ("order", "labels", "remaining"):
                    self.assertEqual(arm[name], path[name][:2*b+int(name == "remaining")])

    def test_invalid_contract_fails_before_reading(self):
        def forbidden(_):
            self.fail("queried a device before checking the contract")

        invalid = [(p, [1], True) for p in ("cold", "stress", "scan", "invalid")]
        invalid += [("tile", [1], trust) for trust in (False, None, 1)]
        invalid += [("pulse", budgets, True) for budgets in
                    ([], [0], [-1], [1, 3], [1, 1], [True], [1.0], ["1"])]
        for panel, budgets, trusted in invalid:
            with self.subTest(panel=panel, budgets=budgets, trust=trusted):
                with self.assertRaises(ValueError):
                    fit_safe(forbidden, forbidden, self.seeds[0], budgets, panel,
                             trusted_layout=trusted)
