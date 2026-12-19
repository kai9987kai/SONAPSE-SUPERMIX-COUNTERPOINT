"""Fixture checks use literal wire IDs where independence matters."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from counterpoint import events as e, oracle, witness, world
from tools import verify_witness as verifier

ROOT = Path(__file__).resolve().parents[1]
PROOF = json.loads((ROOT / "data" / "witness.json").read_text(encoding="utf-8"))


class ContractTests(unittest.TestCase):
    def test_wire_names(self):
        self.assertEqual(e.EVENTS, (
            "SET_A0", "SET_A1", "SET_B0", "SET_B1",
            "DRAFT_A0", "DRAFT_A1", "DRAFT_B0", "DRAFT_B1",
            "DISTRACTOR", "QUERY_A", "QUERY_B", "QUERY_XOR", "RESET",
        ))
        self.assertEqual(e.ACTIONS, ("WAIT", "LEFT", "RIGHT", "UNKNOWN"))
        for names in (e.EVENTS, e.ACTIONS):
            self.assertEqual([getattr(e, name) for name in names], list(range(len(names))))

    def check_trace(self, rows):
        state = 0
        for event, next_state, action in rows:
            self.assertEqual(oracle.step(state, event), (next_state, action))
            state = next_state

    def test_one_slot_ignored_draft_after_overwrite(self):
        self.check_trace([
            (9, 0, 3), (1, 6, 0), (0, 3, 0), (5, 3, 0), (8, 3, 0),
            (9, 3, 1), (9, 3, 1), (12, 0, 0), (9, 0, 3),
        ])

    def test_two_slots_unknown_xor_and_reset(self):
        self.check_trace([
            (11, 0, 3), (3, 2, 0), (11, 2, 3), (0, 5, 0), (6, 5, 0),
            (5, 5, 0), (11, 5, 2), (10, 5, 2), (2, 4, 0), (11, 4, 1),
            (12, 0, 0), (10, 0, 3), (11, 0, 3),
        ])

    def test_reject_before_indexing(self):
        for bad in (-1, 13, 255, None, False, 1.0, "3"):
            with self.subTest(event=bad):
                with self.assertRaises(ValueError):
                    oracle.step(0, bad)
                with self.assertRaises(ValueError):
                    world.tick(world.EMPTY, bad)
        for bad in (-1, 9, 255, True, 1.0):
            with self.assertRaises(ValueError):
                oracle.step(bad, 0)

    def test_mutating_copy_cannot_change_oracle(self):
        damaged = oracle.table()
        damaged[0][9] = (0, 2)
        self.assertEqual(oracle.step(0, 9), (0, 3))


class CertificateTests(unittest.TestCase):
    def test_fixed_point_needs_more_than_immediate_outputs(self):
        # Reachable row 3 duplicates row 0. Row 4 is unreachable. Rows 0 and
        # 1 have equal immediate outputs but disagree on the suffix [0, 1].
        table = [
            [(1, 0), (3, 0)], [(2, 0), (1, 0)], [(2, 0), (2, 1)],
            [(1, 0), (3, 0)], [(4, 3), (4, 3)],
        ]
        reduced = witness.minimize(table, (0, 1))
        self.assertEqual(len(reduced), 3)
        self.assertIsNone(witness.product(table, reduced, (0, 1))[1])
        self.assertEqual(witness.product(table, table, (0, 1), (0, 1))[1], [0, 1])

    def test_independent_and_generator_bfs_agree_on_another_error(self):
        damaged = oracle.table()
        damaged[8][11] = (8, 2)
        _, mismatch = witness.product(oracle.table(), damaged)
        self.assertEqual(mismatch, [1, 3, 11])
        _, trace = verifier.check_candidate(damaged)
        self.assertEqual(trace, witness.replay(oracle.table(), damaged, mismatch))
        self.assertEqual(trace[-1], [11, 8, 1, 8, 2])

    def test_checked_in_proof_and_delayed_group(self):
        self.assertEqual(PROOF, json.loads(json.dumps(witness.build())))
        result = verifier.verify(PROOF)
        self.assertEqual(result["minimum_states"], {"fork": 2, "one_slot": 3, "two_slot": 9})
        self.assertEqual(result["wrong_merge"], [[1, 6, 0, 3, 0], [9, 6, 2, 3, 1]])
        self.assertEqual(len(PROOF["two_slot"]["separators"]), 36)
        group = PROOF["calibration"]
        endings = {bytes(w[-16:] + group["probe"]) for w in group["histories"]}
        self.assertEqual(endings, {bytes([8] * 16 + [9])})
        self.assertEqual(group["answers"], [3, 1, 2])

    def test_bounds_apply_only_to_the_registered_language(self):
        for scope in ("fork", "one_slot"):
            rows = PROOF[scope]["machine"]
            self.assertEqual(verifier.check_candidate(rows, scope)[1], [])
            self.assertTrue(verifier.check_candidate(rows)[1])

    def test_incorrect_certificates_fail(self):
        mutations = [
            lambda d: d["two_slot"]["separators"].pop(),
            lambda d: d["one_slot"]["separators"].append([0, 1, [9]]),
            lambda d: d["two_slot"]["machine"][0].pop(),
            lambda d: d["two_slot"]["machine"][3][10].__setitem__(1, 2),
            lambda d: d["two_slot"]["machine"][0][5].__setitem__(0, -1),
            lambda d: d["one_slot"]["prefixes"][1].append(2),
            lambda d: d["fork"]["separators"][0].__setitem__(2, [10]),
            lambda d: d["fork"]["prefixes"][0].append(9),
            lambda d: d["calibration"]["histories"][0].pop(),
            lambda d: d["negative"]["trace"].pop(),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                doc = deepcopy(PROOF)
                mutate(doc)
                with self.assertRaises(ValueError):
                    verifier.verify(doc)

    def test_checker_needs_no_project_imports_or_assertions(self):
        command = [sys.executable, "-I", "-S", "-O", str(ROOT / "tools" / "verify_witness.py")]
        result = subprocess.run(command, check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(result.stdout), verifier.verify(PROOF))
