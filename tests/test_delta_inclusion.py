"""Validate the universal-history tradeoff using direct task semantics."""
from itertools import permutations
import unittest

from challenge.domain import trace
from tools.delta_inclusion import certificate, lost


class Inclusion(unittest.TestCase):
    def test_complete_witnesses(self):
        result = certificate()
        self.assertEqual((result["imperfect"],result["comparisons"],result["losses"]),(23,506,506))
        letters = "ACSI"
        names = {"".join(p) for p in permutations(letters)} - {letters}
        self.assertEqual(set(result["witnesses"]),names)
        def output(name,word):
            commands = dict(zip(letters,(4,5,6,8)))
            mapping = dict(zip(commands.values(),map(commands.get,name)))
            return trace([mapping.get(e,e) for e in word])
        for old,row in result["witnesses"].items():
            self.assertEqual(set(row),names-{old})
            for new,word in row.items():
                expected = trace(word)
                self.assertEqual(output(old,word),expected)
                self.assertEqual(output(new,word)[:-1],expected[:-1])
                self.assertNotEqual(output(new,word)[-1],expected[-1])

    def test_no_crossing(self):
        correct, wrong = [[(0,0)]], [[(0,1)]]
        self.assertIsNone(lost(correct,wrong,correct))
        self.assertIsNone(lost(correct,correct,correct))
        self.assertEqual(lost(correct,correct,wrong),[0])
