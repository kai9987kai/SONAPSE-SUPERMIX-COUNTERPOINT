"""The theoretical exact ceiling is independent of sampled histories and mounts."""
import unittest

from tools.delta_bounds import attainable, study


class ExactFrontier(unittest.TestCase):
    def test_branches_may_ask_different_questions(self):
        # Leaders 1, 2, 4 and 8. Only leaders 2 and 8 are supported.
        # One question separates the two pairs. Each pair has its own
        # separating follow-up, neither of which separates the other pair.
        inert = (15,)
        menus = [[(3,12)],[(1,14),(4,11)],[inert],[inert]]
        self.assertEqual(attainable(15,10,menus),[(0,0),(1,1),(2,2)])
        self.assertEqual(attainable(15,10,[[inert]]*4),[(0,0)])
        self.assertEqual(attainable(15,5,[[inert]]*4),[(1,1)])

    def test_all_drawing_orders(self):
        report = study()
        self.assertEqual(len(report),7)
        for panel,row in report.items():
            self.assertEqual((row["orders"],row["mounts"]),(24,96))
            for order in row["details"]:
                first,second = order["lexicographic_max"]
                self.assertLessEqual(second,order["max_second"])
                self.assertEqual(first,order["local_sorted"][0])
                self.assertEqual(first,order["targeted_sorted"][0])
                if panel in ("pulse","blackout"):
                    self.assertEqual(second,3)
                if panel in ("ring","tile","paired"):
                    self.assertEqual(second,4)
