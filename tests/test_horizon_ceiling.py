"""Check theoretical Cold ceilings and actual policies on all device assignments."""
import unittest

from horizon import replay
from tools import horizon_ceiling as ceiling
from tools.audit_horizon import WORDS, product, truth


def recover(menu_seed):
    # Every binding gets exactly the same seed. No info about the binding is
    # available to the learner except the requested device outputs.
    arms = ("targeted", "entropy", "peak")
    counts = {b: dict.fromkeys(arms, 0) for b in (1, 2)}
    for key in ceiling.bindings():
        def device(q):
            s, e, j = q
            return truth(WORDS[s, key[e], j])[-1]

        models, _ = replay.fit(lambda w: truth(list(w))[-1], device, menu_seed,
                               (1, 2), "cold", arms)
        columns = [key.index(e) for e in range(9)] + [9, 10, 11, 12]
        for b, predictions in models.items():
            for arm, table in predictions.items():
                rows = [[row[j] for j in columns] for row in table]
                counts[b][arm] += int(not product(rows)[1])
    return counts


class CeilingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = ceiling.analyze()

    def test_binary_probe_bound(self):
        self.assertEqual(self.report["bindings"], 24)
        self.assertEqual(self.report["programs"], 840)
        self.assertEqual(self.report["eligible_questions"], 462)
        self.assertEqual(self.report["modal_answer_counts"], {1: 342, 2: 120})
        self.assertEqual(self.report["distinct_modal_splits"], 12)

    def test_greedy_extremes_and_optimal_tree(self):
        for b, ceiling, low, high in (("1", 4, 4, 4), ("2", 16, 6, 7)):
            result = self.report["by_replay"][b]
            self.assertEqual(result["exact_ceiling"], ceiling)
            self.assertEqual((result["entropy_min"], result["entropy_max"]), (low, high))
            self.assertEqual((result["peak_min"], result["peak_max"]), (ceiling, ceiling))

    def test_production_policies_with_identical_menus(self):
        for seed, expected in self.report["entropy_by_answer_for_fixed_menu_seed"].items():
            observed = recover(int(seed))
            for b in observed:
                with self.subTest(menu=seed, replay=b):
                    optimum = self.report["by_replay"][str(b)]["exact_ceiling"]
                    self.assertEqual(observed[b], dict(targeted=optimum, peak=optimum,
                                                       entropy=expected[2*b-1]))
