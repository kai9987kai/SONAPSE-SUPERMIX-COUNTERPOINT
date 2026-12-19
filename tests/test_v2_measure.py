import unittest
from copy import deepcopy
import numpy as np
from challenge import learn, domain, measure
from challenge.campaign import validate_ledger


class PairedTest(unittest.TestCase):
    def test_no_partial_credit(self):
        groups = [{"cell":"example","words":[[9,0,9], [9,1,9]]},
                  {"cell":"different_length","words":[[0,8,8,9], [1,8,8,9]]}]
        batch = measure.Batch(groups)
        model = domain.table()
        model[0][9] = (0, 1)
        scores, records = batch.score(model)
        self.assertEqual(records[0], [[1, 0], [2, 0]])
        self.assertEqual(scores["example"]["successes"], 1)
        self.assertEqual(scores["example"]["complete"], 0)
        self.assertEqual(scores["different_length"]["ticks"], 8)
        self.assertEqual(scores["different_length"]["complete"], 1)

    def test_pair_bootstrap(self):
        gains = np.array([[1, 1, 1, 1], [-1, -1, -1, -1]])
        group, crossed = measure.bootstrap(gains, [[0,1],[2,3]], 500, 17)
        self.assertEqual(group, [0, 0])
        self.assertEqual(crossed, [-1, 1])

    def test_ledger(self):
        _, receipt = learn.learn(lambda w:domain.trace(w)[-1], 43, [4, 8])
        validate_ledger(receipt, 43, [4, 8])
        for mutate in (lambda x:x["common"].pop(), lambda x:x["arms"]["predictive"]["labels"].pop(),
                       lambda x:x["screen"].reverse()):
            copy = deepcopy(receipt)
            mutate(copy)
            with self.assertRaises(ValueError):
                validate_ledger(copy, 43, [4, 8])
