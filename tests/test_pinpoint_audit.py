from io import BytesIO
import unittest

import numpy as np

from pinpoint.stats import gate
from tools import audit_pinpoint as audit
from tools.audit_v2 import ACCESS, PROBES, truth
from tools.audit_frontier import SIG


def tables():
    data = bytearray(b"CPT1\x12\x0d\x00\x00")
    for prefix in ACCESS:
        for event in range(13):
            word = prefix + [event]
            sig = [truth(word + probe)[-1] for probe in PROBES]
            data.extend((SIG.index(sig), truth(word)[-1]))
    good = bytes(data)
    data[8+2*8] = 1  # IDLE incorrectly writes A in the empty state.
    return good, bytes(data)


def mini_panel():
    # Hand-written toy histories exercise the archive contract independently
    # of all generators. Different leading delays prevent duplicate histories.
    groups = []
    for i, cell in enumerate(audit.CELLS):
        second = 8 if cell in ("unknown", "partial") else 1
        words = [[8]*(100+i) + [cue] + [8]*8 + [9] for cue in (0, second)]
        groups.append(dict(cell=cell, index=0, delay=8, words=words))
    return audit.Locked(groups, 1, set())


class PinpointAuditTest(unittest.TestCase):
    def test_registry_order_and_model_evidence(self):
        good, bad = tables()
        products = [dict(visited=18, witness=[]), audit.inspect(bad)[0]]
        registry = audit.Registry(good + bad, products)
        with self.assertRaisesRegex(ValueError, "first occurrence"):
            registry.bind(1, bad, [])
        registry.bind(0, good, [])
        registry.bind(0, good, [])
        registry.bind(1, bad, [])
        self.assertEqual(registry.used, 2)
        self.assertEqual(registry.exact.tolist(), [True, False])
        with self.assertRaisesRegex(ValueError, "incorrect bytes"):
            registry.bind(0, bad, [])
        with self.assertRaisesRegex(ValueError, "paid evidence"):
            registry.bind(0, good, [(0, 3)])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.Registry(good + good, products)
        with self.assertRaisesRegex(ValueError, "product mismatch"):
            audit.Registry(good + bad, products[:1]*2)

    def test_stream_validity_and_repeated_slots(self):
        panel = mini_panel()
        answers = panel.labels
        self.assertEqual(int((answers == 3).sum()), 2)
        first = np.full_like(answers, -1)
        raw, scores = bytearray(), []
        for i in range(2):
            if i:
                first[-1, 0] = 2
            raw.extend(np.stack((answers, first), axis=2).tobytes())
            scores.append(panel.summary(answers, first, (first >= 0).astype(int))[0])
        counts, bits = audit.archive(BytesIO(raw), panel, scores)
        self.assertEqual(bits.shape, (2, 1))
        # The same table pair occurs twice and both occurrences must contribute.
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
        scores[0]["partial"]["complete"] = 0
        with self.assertRaisesRegex(ValueError, "wrong counts"):
            audit.archive(BytesIO(raw), panel, scores)

    def test_independent_confidence_bounds_and_decision(self):
        for wins, losses in ((0, 0), (0, 512), (512, 0), (51, 0), (44, 11),
                             (80, 17), (80, 18), (410, 102), (201, 201)):
            r = dict(wins=wins, losses=losses, ties=512-wins-losses,
                     by_cell=dict.fromkeys(audit.PRIMARY, .2), crossed95=[.01, .3])
            expected = audit.gate(r)
            audit.compare(gate(r), expected, "gate")
            with self.assertRaises(ValueError):
                audit.compare(dict(gate(r), loss_upper95=.5), expected, "corrupt bound")
