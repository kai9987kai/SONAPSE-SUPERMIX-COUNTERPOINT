"""Byte contracts and live C99 negative tests for the standalone runtime."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from counterpoint.export import decode, encode
from tools import parity


# Hand-encoded fixture. Writes latch a bit, QUERY_A reads it, RESET clears it.
LATCH_V1 = (
    b"CPT1\x02\x0d\x00\x00"
    + bytes([0, 0, 1, 0]) + bytes([0, 0]) * 7 + bytes([0, 1, 0, 3, 0, 3, 0, 0])
    + bytes([0, 0, 1, 0]) + bytes([1, 0]) * 7 + bytes([1, 2, 1, 3, 1, 3, 0, 0])
)
EVENTS = bytes([1, 4, 8, 9, 12, 9])
TRACE = bytes([1, 0, 1, 0, 1, 0, 1, 2, 0, 0, 0, 1])


class BinaryContract(unittest.TestCase):
    def test_hand_encoded_and_capacity(self):
        table = decode(LATCH_V1)
        self.assertEqual(table, parity.cells(LATCH_V1))
        self.assertEqual(encode(table), LATCH_V1)
        self.assertEqual(parity.reference(table, EVENTS), TRACE)
        for count in [1, 9, 39]:
            rows = [[(0, 0)] * 13] * count
            data = encode(rows)
            self.assertEqual(len(data), 8 + 26 * count)
            self.assertEqual(decode(data), rows)

    def test_both_readers_reject_bad_data(self):
        bad = [LATCH_V1[:i] for i in range(len(LATCH_V1))] + [LATCH_V1 + b"\0"]
        for i, value in [(0, 0), (3, 50), (4, 0), (4, 40), (5, 1), (6, 1),
                         (7, 1), (8, 2), (9, 4), (58, 1), (59, 1)]:
            bad.append(LATCH_V1[:i] + bytes([value]) + LATCH_V1[i + 1:])
        for data in bad:
            for reader in (decode, parity.cells):
                with self.subTest(data=data, reader=reader), self.assertRaises(ValueError):
                    reader(data)

    def test_encoder_rejects_invalid_indices(self):
        row = [(0, 0)] * 13
        for table in ([], [row] * 40, [row[:-1]], [row + [(0, 0)]]):
            with self.assertRaises(ValueError):
                encode(table)
        for value in ((1, 0), (0, 4), (0, -1), (-1, 0), (True, 1), (0, 1.0)):
            with self.assertRaises(ValueError):
                encode([[value] + row[1:]])

    def test_native_latch_restarts_and_rejects_bad_files(self):
        try:
            cc = parity.compiler()
        except FileNotFoundError as exc:
            self.skipTest(str(exc))
        root = parity.ROOT / "build"
        root.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=root) as tmp:
            folder = Path(tmp)
            exe, _ = parity.build(folder, 2, cc)
            names = parity.malformed(exe, LATCH_V1, folder)
            self.assertTrue({"bad_state", "version", "reset", "changed_table",
                             "canonical_event", "raw_event", "bad_cursor"} <= set(names))
            table, stream = folder / "t", folder / "e"
            table.write_bytes(LATCH_V1)
            stream.write_bytes(EVENTS)
            left, right, saved = folder / "left", folder / "right", folder / "saved"
            for cut in (0, 3, len(EVENTS)):
                parity.invoke([exe, table, stream, left, "-", "--save", str(cut), saved])
                parity.invoke([exe, table, stream, right, "-", "--resume", saved])
                self.assertEqual(saved.read_bytes()[:9], b"CPS1" +
                                 bytes([1 if cut == 3 else 0, cut, 0, 0, 0]))
                self.assertEqual(left.read_bytes(), TRACE[:2*cut])
                self.assertEqual(right.read_bytes(), TRACE[2*cut:])
