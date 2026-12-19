"""Certificate and adversarial checks specific to the pending-edit contract."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from challenge import certificate, domain
from counterpoint.export import encode
from tools import verify_v2

ROOT = Path(__file__).resolve().parents[1]


class PendingProof(unittest.TestCase):
    def setUp(self):
        self.rows = domain.table()
        self.proof = certificate.build(self.rows)

    def test_full_product_and_depths(self):
        self.assertEqual(verify_v2.product(self.rows), (18, []))
        self.assertEqual(json.loads(json.dumps(self.proof)), self.proof)
        report = verify_v2.verify(self.proof)
        self.assertEqual(report["minimum_states"], 18)
        self.assertEqual(report["separator_lengths"], {"1": 144, "2": 8, "3": 1})
        self.assertEqual(report["wrong_merge"], [4, 0, 6, 9])
        self.assertEqual(self.proof["negative"]["trace"][-1][2::2], [3, 1])
        i, j, word = next(entry for entry in self.proof["separators"] if len(entry[2]) == 3)
        self.assertEqual([self.proof["prefixes"][k] for k in (i, j)], [[], [4]])
        self.assertEqual(word, [0, 6, 9])

    def test_longer_but_distinguishing_is_rejected(self):
        for depth in (1, 2):
            proof = deepcopy(self.proof)
            entry = next(e for e in proof["separators"] if len(e[2]) == depth)
            # IDLE before a valid separator yields different outputs but wastes one tick.
            entry[2].insert(0, 8)
            with self.subTest(depth=depth), self.assertRaisesRegex(ValueError, "not shortest"):
                verify_v2.verify(proof)

    def test_corruption(self):
        for mutate in (
            lambda p: p["prefixes"][0].append(4),
            lambda p: p["separators"].pop(),
            lambda p: p["separators"].append(p["separators"][0]),
            lambda p: p["separators"][0].__setitem__(2, [8]),
            lambda p: p["separators"][0].__setitem__(2, [True]),
            lambda p: p["machine"][0][4].__setitem__(0, 0),
            lambda p: p["machine"][0][0].__setitem__(0, -1),
            lambda p: p["machine"][0][9].__setitem__(1, 2),
            lambda p: p["negative"]["trace"].pop(),
            lambda p: p.__setitem__("reachable_product", 17),
        ):
            proof = deepcopy(self.proof)
            mutate(proof)
            with self.subTest(mutate=mutate), self.assertRaises(ValueError):
                verify_v2.verify(proof)

    def test_arbitrary_candidate_and_strict_bytes(self):
        data = encode(self.rows)
        self.assertEqual(len(data), 476)
        self.assertEqual(verify_v2.product(verify_v2.decode(data)), (18, []))
        for bad in [data[:-1], data + b"!", b"CPT2" + data[4:], data[:-2] + bytes([1, 0]),
                    data[:8] + bytes([18]) + data[9:]]:
            with self.assertRaises(ValueError):
                verify_v2.decode(bad)
        single = [[(0, 0)] * 13]
        # Before the first query, the product has discovered the empty pair,
        # four distinct write outcomes and the armed empty pair.
        self.assertEqual(verify_v2.product(single), (6, [9]))

    def test_standalone_optimized_cli(self):
        with TemporaryDirectory() as tmp:
            proof = Path(tmp) / "proof.json"
            program = Path(tmp) / "controller.cpt"
            proof.write_text(json.dumps(self.proof), encoding="utf-8")
            program.write_bytes(encode(self.rows))
            command = [sys.executable, "-I", "-S", "-O", str(ROOT / "tools/verify_v2.py"),
                       str(proof), "--candidate", str(program)]
            run = subprocess.run(command, capture_output=True, text=True, check=True, cwd=tmp)
            self.assertEqual(json.loads(run.stdout)["candidate_product_states"], 18)
            # Remove only the ARM transition from the initial state.
            damaged = deepcopy(self.proof["machine"])
            damaged[0][4] = [0, 0]
            program.write_bytes(encode(damaged))
            run = subprocess.run(command, capture_output=True, text=True, cwd=tmp)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("[4, 0, 6, 9]", run.stderr)
