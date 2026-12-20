"""The workload interpolation is descriptive. Check both sides of exact ties."""
from fractions import Fraction
from math import ceil
from unittest import TestCase

from tools.pooled_mixture import (UNIT,add_axis,evaluate,family_counts,inside,
                                  interpolate,points,regions)


class Mixture(TestCase):
    def test_rational_intervals_include_holes_and_isolated_ties(self):
        cuts = points([(2,-1),(-1,3),(4,-2),(0,9),(-1,-1),(0,0)])
        self.assertEqual(cuts,[0,Fraction(1,4),Fraction(2,3),1])
        def accept(q):
            return q==0 or (q>=Fraction(1,4) and q!=Fraction(2,3))
        ranges = regions(cuts,accept)
        self.assertEqual(ranges,[[[0,1],True,[0,1],True],
                                 [[1,4],True,[2,3],False],
                                 [[2,3],False,[1,1],True]])
        for i in range(241):
            q = Fraction(i,240)
            self.assertEqual(inside(ranges,q),accept(q))
        self.assertEqual(regions(cuts,lambda q:True),[[[0,1],True,[1,1],True]])
        self.assertEqual(regions(cuts,lambda q:False),[])

    def test_tie_at_open_end_and_sign_on_either_side(self):
        item = dict(family=[[42,42]]*4,scores={(0,0):890,(-1,1):20,(2,2):90},
                    lower=[-1,1])
        before,at,after = [evaluate(item,q,1000,25) for q in
                           (Fraction(499,1000),Fraction(1,2),Fraction(501,1000))]
        self.assertEqual((before["wins"],before["losses"]),(90,20))
        self.assertTrue(before["five"])
        self.assertFalse(before["band"])
        self.assertEqual((at["wins"],at["losses"]),(90,0))
        self.assertEqual(at["lower"],0)
        self.assertFalse(at["five"])
        self.assertTrue(after["five"] and after["band"])
        item["family"][0] = [-1,1]
        self.assertFalse(evaluate(item,Fraction(1,4),1000,25)["five"])
        self.assertFalse(evaluate(item,Fraction(1,4),1000,19)["band"])

    def test_preserve_device_pairing_and_family_order(self):
        from tools.pooled_mixture import SUITES
        rows = [bytearray(28) for _ in range(5)]
        for row,ids in zip(rows,[(1,0),(2,1),(1,1),(0,1),(1,0)],strict=True):
            row[14:16] = bytes(ids)
        records = {}
        for name,values in (("double",[10,4,3]),("long",[9,1,2])):
            for i,cell in enumerate(SUITES[name]):
                records[cell] = [dict(complete=x*(i+1)) for x in values]
        by,pairs = family_counts(records,b"".join(rows),14,0,1,("double","long"))
        self.assertEqual(pairs,{(-60,-80):2,(-10,10):1,(0,0):1,(60,80):1})
        self.assertEqual(by,[[-7*i,-7*i] for i in range(1,5)])
        q = Fraction(1,3)
        self.assertEqual(sum(interpolate(line,q)*n for line,n in pairs.items()),
                         sum(interpolate(line,q) for line in by))

    def test_registered_quantile_uses_fractional_float_index(self):
        from tools.pooled_mixture import crossed_endpoint
        # 0.975 * 19999 is slightly below 19499.025 in binary64.
        ordered = [0]*19500+[1]*500
        self.assertEqual(crossed_endpoint(ordered,1,.975),.975*19999-19499)
        self.assertNotEqual(crossed_endpoint(ordered,1,.975),.025)
        self.assertEqual(crossed_endpoint(ordered,1,.025),0.)
        self.assertEqual(crossed_endpoint([1,2],4,.75),.4375)

    def test_common_deviation_rounding_is_conservative(self):
        peaks = [0]*4
        self.assertEqual(add_axis(peaks,[3,3,3,3],3),1)
        self.assertEqual(peaks,[0]*4)
        self.assertEqual(add_axis(peaks,[1,1,7,7],4),3)
        self.assertEqual(peaks,[UNIT]*4)
        axis = [10**10,-10**10,0,1]
        scale = add_axis(peaks,axis,0)
        self.assertLess(4*(scale-1)**2,sum(v*v for v in axis))
        self.assertGreaterEqual(4*scale**2,sum(v*v for v in axis))
        self.assertEqual(peaks,[max(UNIT,ceil(Fraction(abs(v)*UNIT,scale))) for v in axis])
        with self.assertRaises(ValueError):
            add_axis(peaks,[0],0)
