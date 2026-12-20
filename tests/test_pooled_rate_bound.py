"""Tests for the interval exclusion certificates, including ties and missing coverage."""
from copy import deepcopy
from random import Random
from unittest import TestCase

from tools.pooled_rate_bound import (DEN, SCALE, SUITES, check_cover, margins,
                                     projection, upper)


class RateCertificate(TestCase):
    def test_relaxation_dominates_joint_outcomes(self):
        rng = Random(1984)
        m = 23
        for _ in range(20):
            # Include ties at the endpoints, changes of winner and intervals of ties.
            rows = [[tuple(rng.randint(-m,m) for _ in range(2)) for _ in range(4)] for _ in range(4)]
            rows[0] = [(0,0)]*4
            rows[1] = [(-1,1)]*4
            for lo,hi in ((0,DEN),(500,500),(500,701),(350,500)):
                high = margins(rows,lo,hi,m)
                for q in {lo,hi,(lo+hi)//2,500}:
                    gaps = [[(DEN-q)*a+q*b for a,b in row] for row in rows]
                    w = sum(sum(r)>0 for r in gaps)
                    l = sum(sum(r)<0 for r in gaps)
                    actual = [20*sum(c) for c in zip(*gaps,strict=True)]
                    actual.extend([m*DEN*z for z in (20*(w+l)-8,4*(w-4*l),4-20*l)])
                    self.assertTrue(all(x<=y for x,y in zip(actual,high,strict=True)))
                    self.assertEqual(tuple(actual),margins(rows,q,q,m))

    def test_missing_span_changed_value_and_inactive_peer(self):
        same = ((1,1),)*4
        blocks = [(3,{"guarded":same},[same])]
        scores = {k:[12,9] for names in SUITES.values() for k in names}
        args = (blocks,scores,12,("guarded",),False)
        weights = {"range/guarded/single/1/4":SCALE}
        value = -3*8*12*DEN*SCALE
        self.assertEqual(upper(*args,0,600,weights),value)
        cells = [dict(lo=a,hi=b,weights=weights,upper=str(value)) for a,b in ((0,410),(410,600))]
        record = dict(excluded=cells,through=600,unresolved=[600,601])
        self.assertEqual(check_cover(record,*args),600)
        for delta in (dict(lo=411),dict(upper=str(value-1)),dict(weights={}),
                      dict(weights={"range/local/single/1/4":SCALE}),
                      dict(weights={"full/guarded/single/1/4":SCALE}),
                      dict(weights={"range/guarded/single/1/4":-SCALE})):
            altered = deepcopy(record)
            altered["excluded"][1].update(delta)
            with self.assertRaises(ValueError):
                check_cover(altered,*args)

    def test_public_population_does_not_count_ties_as_changes(self):
        scores = {k:[12,8,7 if s in ("single","double") else 10]
                  for s,names in SUITES.items() for k in names}
        controls = (0,1,1,1,1,1,1,1,1)
        altered = (0,1,1,2,2,1,1,1,1)
        counts = {(controls,controls,controls,altered):100}
        p = projection(counts,scores,("guarded","local"))
        self.assertEqual(p["placements"],400)
        self.assertEqual(p["comparisons"],8)
        self.assertEqual(p["positive"],[[[1,3],False,[1,1],True]])
        self.assertEqual(p["positive"],p["nonnegative"])
        exact = (0,0,1,2,2,1,1,1,1)
        with self.assertRaisesRegex(ValueError,"lost an exact"):
            projection({(controls,controls,controls,exact):100},scores,("guarded",))
