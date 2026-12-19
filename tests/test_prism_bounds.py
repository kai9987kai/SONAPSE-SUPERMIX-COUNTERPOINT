"""Contrast independent identification bounds with every real device binding."""
import unittest

from challenge.learn import probe_word
from frontier.campaign import answer
from horizon.campaign import translate
from prism.replay import fit, COMMON
from tools.horizon_ceiling import bindings
from tools.prism_bounds import Survey, eligible
from tools.verify_v2 import product


class BoundsTest(unittest.TestCase):
    def test_leaf_rule(self):
        # Peak predicts the lowest index in each set, so splitting off
        # 0b110 would change a wrong answer into another wrong answer.
        self.assertFalse(eligible(6,(7,)))
        self.assertTrue(eligible(4,(7,)))
        self.assertTrue(eligible(5,(7,)))
        self.assertTrue(eligible(6,()))

    def test_optima_are_achieved_on_all_permutations(self):
        experiment = Survey()
        for panel in COMMON:
            expected = experiment.examine(7011,panel)
            counts = [0]*4
            for key in bindings():
                def device(q):
                    s,e,j = q
                    return answer(probe_word((s,key[e]),j))
                fitted,_ = fit(answer,device,7011,[1,2],panel,["peak","targeted"])
                for j,arm in enumerate(["peak","targeted"]):
                    for b in (1,2):
                        table = translate(fitted[b][arm],key)
                        counts[2*j+b-1] += int(not product(table)[1])
            self.assertEqual(counts,expected[:4],panel)
            if panel=="cold":
                self.assertEqual(expected,[4,16,4,16,4,16])
