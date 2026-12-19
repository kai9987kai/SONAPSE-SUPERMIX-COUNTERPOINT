"""Independent tests of exact inclusion and shortest two-sided witnesses."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.trace_dominance import compare, decode, relation, witnesses, write_report

RUN = Path(__file__).resolve().parents[1] / "runs" / "v2"


def blank(n=1):
    return [[(0, 0)] * 13 for _ in range(n)]


def outputs(rows, word):
    state = 0
    result = []
    for x in word:
        state, y = rows[state][x]
        result.append(y)
    return result


class InclusionTests(unittest.TestCase):
    def test_immediate_differences_and_ties(self):
        r, a, b = blank(), blank(), blank()
        self.assertEqual(witnesses(r, a, b), {"targeted": None, "other": None})
        a[0][8] = (0, 1)
        self.assertEqual(relation(witnesses(r, a, b)), "peer_superset")
        b[0][8] = (0, 2)
        # Two distinct wrong answers give the same language of correct words.
        self.assertEqual(relation(witnesses(r, a, b)), "equal")
        b[0][0] = b[0][1] = (0, 2)
        a[0][11] = (0, 1)
        self.assertEqual(witnesses(r, a, b), {"targeted": [0], "other": [11]})

    def test_wrong_prefix_excludes_later_divergence(self):
        r, a, b = blank(), blank(2), blank(2)
        # On 0,1 the peer gets the terminal output right but both failed at 0.
        a[0][0], b[0][0] = (1, 1), (1, 2)
        a[1][1] = (1, 2)
        self.assertEqual(relation(witnesses(r, a, b)), "equal")
        b[0][0] = (1, 0)
        b[1][1] = (1, 2)
        self.assertEqual(witnesses(r, a, b), {"targeted": None, "other": [0]})

    def test_exhaustive_shortlex_and_triple_identity(self):
        r, a, b = blank(2), blank(2), blank(2)
        # Distinguish triples even if two state IDs are unchanged. Also
        # allow multiple words reaching the same triple and a cycle.
        r[0][2] = r[0][3] = (1, 0)
        r[1][5] = r[1][6] = (1, 2)
        a[0][0] = a[0][1] = (1, 0)
        a[1][7] = (0, 2)
        b[0][4] = b[0][2] = (1, 0)
        b[1][5] = (1, 2)
        b[1][7] = (0, 2)
        expected = {"targeted": None, "other": None}
        for length in range(1, 4):
            for word in product(range(13), repeat=length):
                ref = outputs(r, word)
                t, p = outputs(a, word) == ref, outputs(b, word) == ref
                if t != p:
                    key = "targeted" if t else "other"
                    if expected[key] is None:
                        expected[key] = list(word)
        self.assertEqual(expected, {"targeted": [2, 7], "other": [0, 7]})
        self.assertEqual(witnesses(r, a, b), expected)

    def test_missing_direction_requires_exhaustion(self):
        r, a, b = blank(), blank(), blank(18)
        for i in range(17):
            b[i][0] = (i+1, 0)
        b[-1][11] = (0, 1)
        self.assertEqual(witnesses(r, a, b), {"targeted": [0]*17+[11], "other": None})

    def test_malformed_program_and_archive(self):
        data = b"CPT1" + bytes([18, 13, 0, 0]) + bytes(18*26)
        self.assertEqual(decode(data), blank(18))
        for bad in (data[:-1], b"BAD!" + data[4:], data + bytes(1),
                    data[:-2] + bytes((1, 0)), data[:8] + bytes([18]) + data[9:]):
            with self.assertRaises(ValueError):
                decode(bad)
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "receipt.json").write_text('{"sha256": {"missing": "0"}}')
            with self.assertRaisesRegex(ValueError, "receipt mismatch"):
                compare(root)
            with self.assertRaisesRegex(ValueError, "outside"):
                write_report(root, root / "ignored.json")


@unittest.skipUnless((RUN / "receipt.json").exists(), "sealed v2 campaign is optional")
class ArchivedTables(unittest.TestCase):
    def test_each_witness_replays_and_null_cases_agree(self):
        rows = compare(RUN)
        self.assertEqual(len(rows), 280)
        self.assertEqual(len({(x["seed"], x["budget"], x["peer"]) for x in rows}), len(rows))
        ref = decode((RUN / "reference.cpt").read_bytes())
        for item in rows:
            root = RUN / str(item["seed"]) / str(item["budget"])
            a = decode((root / "targeted.cpt").read_bytes())
            b = decode((root / (item["peer"] + ".cpt")).read_bytes())
            for key in ("targeted", "other"):
                word = item[key]
                if word is None:
                    continue
                truth = outputs(ref, word)
                for machine, direction in ((a, "targeted"), (b, "other")):
                    y = outputs(machine, word)
                    self.assertEqual(y[:-1], truth[:-1])
                    self.assertEqual(y == truth, key == direction)
        sample = {x["seed"]: x for x in rows if x["peer"] == "predictive" and x["budget"] == 16}
        self.assertEqual(sample[113]["targeted"], [0, 4, 6, 10])
        self.assertEqual(sample[113]["other"], [1, 6, 9])
        self.assertEqual(relation(sample[211]), "targeted_superset")
        self.assertEqual(relation(sample[163]), "equal")
