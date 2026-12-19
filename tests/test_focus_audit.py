from copy import deepcopy
import unittest

import numpy as np

from focus.stats import contrast
from tools import audit_focus as audit
from tools.audit_v2 import ACCESS, PROBES, dataset, replay, truth


def anchor_program():
    """Reference semantics in the learner's access-prefix numbering."""
    table = bytearray(b"CPT1\x12\x0d\x00\x00")
    for prefix in ACCESS:
        for event in range(13):
            word = prefix + [event]
            sig = [truth(word + probe)[-1] for probe in PROBES]
            table.extend((audit.SIG.index(sig), truth(word)[-1]))
    return bytes(table)


class FocusAuditTest(unittest.TestCase):
    def test_independent_product_and_validation_replay(self):
        good = anchor_program()
        proof, signatures = audit.inspect(good)
        self.assertEqual(proof, {"visited": 18, "witness": []})
        self.assertEqual(len(signatures), 18*9*3)
        bad = bytearray(good)
        bad[8+2*8] = 1  # IDLE at the empty state incorrectly sets A.
        bad = bytes(bad)
        self.assertEqual(audit.inspect(bad)[0]["witness"], [8, 9])

        # Small hand-written pairs of unequal history lengths.
        tail = [8]*8 + [9]
        groups = [
            dict(cell="id", index=0, delay=8, words=[[0]+tail, [1]+tail]),
            dict(cell="unknown", index=0, delay=8, words=[[2, 0]+tail, [2, 8]+tail]),
        ]
        panel = audit.Panel(groups, 1, audit.FAMILIAR, set())
        traces = dataset(groups, 1, audit.FAMILIAR, set())
        for program in (good, bad):
            expected = replay(audit.decode(program), traces)
            self.assertEqual(panel.validation(program), expected)
        record = np.stack((panel.labels, np.full_like(panel.labels, -1)), axis=2)
        records = np.stack([record] * len(audit.ARMS))
        scores = {arm: panel.validation(good) for arm in audit.ARMS}
        audit.archived(panel, records, scores)
        scores["weighted"]["unknown"]["complete"] = 0
        with self.assertRaisesRegex(ValueError, "weighted/unknown wrong counts"):
            audit.archived(panel, records, scores)
        answers = panel.labels.copy()
        answers[0, 0] = 3
        with self.assertRaises(ValueError):
            panel.summary(answers, np.full_like(answers, -1))

    def test_reconstruct_paired_statistics_and_detect_tampering(self):
        n = 3
        cells = np.repeat(audit.CELLS, n)
        scores = np.random.default_rng(27).integers(
            0, 2, (7, len(audit.ARMS), len(cells)), dtype=bool)
        archive = []
        for row in scores:
            primary = row[:, -4*n:]
            archive.append((row.reshape(len(row), -1, n).sum(axis=2),
                            (primary[0] & ~primary).sum(axis=1),
                            (~primary[0] & primary).sum(axis=1)))
        reports = {peer: dict(contrast(scores[:, 0], scores[:, j], cells, 100, 4),
                              candidate="targeted", comparator=peer, metric="complete")
                   for j, peer in enumerate(audit.ARMS[1:], 1)}
        self.assertEqual(len(audit.estimates(archive, n, reports)), len(audit.ARMS)-1)
        for key in ("only_targeted", "wins", "gain"):
            changed = deepcopy(reports)
            changed["weighted"][key] += 1
            with self.assertRaises(ValueError):
                audit.estimates(archive, n, changed)

    def test_consistency_and_promotion_are_distinct(self):
        thresholds = dict(win_rate=.8, absolute=.9, gain=.1, loss=.02)
        passing = dict(wins=205, gain=.1, targeted=.9, crossed=.001, layout=.001,
                       by_cell={c: -.02 if c in audit.FAMILIAR else .1 for c in audit.CELLS})
        points = {b: {peer: deepcopy(passing) for peer in audit.ARMS[1:]} for b in audit.FOCAL}

        def decide():
            return audit.decision(points, "joint", 256, thresholds, [4, 8])

        points["1"]["weighted"]["wins"] = 0
        self.assertTrue(decide()["promotion"])
        self.assertFalse(decide()["gates"]["1"]["weighted"])
        points["4"]["joint"]["gain"] = .099
        self.assertTrue(decide()["consistent"])
        self.assertFalse(decide()["promotion"])
        points["8"]["predictive"]["wins"] = 204
        self.assertFalse(decide()["consistent"])
        points["8"]["predictive"]["wins"] = 205
        points["4"]["weighted"]["crossed"] = 0
        self.assertFalse(decide()["consistent"])
