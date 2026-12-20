"""Installation changes use a single shared orientation and keep the denominator."""
from collections import Counter
from itertools import product
from math import comb
import unittest

import numpy as np

from tools.pooled_reorientation import loss_cut,verify_count
from tools.pooled_sensitivity import analyze,first_failure,limits,max_losses


class Installation(unittest.TestCase):
    def test_exact_loss_limit_and_redundant_win_bound(self):
        for n in (1,17,99,256,512,1024,4096):
            k = max_losses(n)
            self.assertEqual(k,loss_cut(n))
            if n<=512:
                def left(k):
                    return sum(comb(n,i)*19**(n-i) for i in range(k+1))
                self.assertLessEqual(left(k),20**(n-1))
                self.assertGreater(left(k+1),20**(n-1))
        with self.assertRaises(ValueError):
            limits(10)
        for n in (512,520):
            cutoff = limits(n)["coverage"]+1
            self.assertEqual(cutoff,(n+9)//10)

    def test_greedy_drops_match_all_assignments(self):
        vals = np.array([[-7,-4,2],[0,1,-3],[2,5,4],[5,-2,0],[-1,-1,-1],[0,4,2]])
        inp = np.array([2,1,1,0,2,0])
        start = vals[np.arange(len(inp)),inp]
        drops = Counter(start-vals.min(axis=1))
        records = [(int(sum(vals[j,k] for j,k in enumerate(path))),np.count_nonzero(inp!=path))
                   for path in product(range(3),repeat=len(inp))]
        for cutoff in range(-19,17):
            best = min((moves for score,moves in records if score<=cutoff),default=None)
            count = first_failure(int(start.sum()),cutoff,drops)
            self.assertEqual(count,best)
            verify_count(vals,inp,cutoff,best)
        with self.assertRaises(ValueError):
            verify_count(vals,inp,-1,0)
        with self.assertRaises(ValueError):
            verify_count(vals,inp,0,None)
        with self.assertRaises(ValueError):
            verify_count(vals,inp,0,1)

    def test_shared_drawings_and_inactive_constraints(self):
        good,bad,tie = (0,1),(1,0),(0,0)
        totals = {"a":[128,0],"b":[128,127]}
        # Every orientation contains a matched pair. The first 100 can
        # only become ties. The other 900 can reverse directly to a loss.
        groups = {(good,(good,tie,tie,tie)):100,(good,(good,good,bad,bad)):900}
        result = analyze(groups,totals,0,1)
        self.assertEqual(result["first_failure"],max_losses(1000)+1)
        self.assertEqual(result["first_criteria"],["loss_upper"])
        self.assertEqual(result["minimum_changes"]["coverage"],None)
        self.assertEqual(result["minimum_changes"]["share"],201)
        self.assertEqual(result["nonpositive_mean"],500)
        self.assertEqual(analyze({(tie,(tie,)*4):1000},totals,0,1)["first_failure"],0)
        self.assertIsNone(analyze({(good,(good,)*4):1000},totals,0,1)["first_failure"])
        with self.assertRaises(ValueError):
            analyze({(good,(bad,)*4):1000},totals,0,1)
