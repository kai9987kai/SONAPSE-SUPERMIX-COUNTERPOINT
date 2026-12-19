"""V4 archive verifier checks use only a temporary development panel."""
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from challenge import domain
from counterpoint.export import encode
from focus import cohort
from tools import native_focus as native, parity


def fixture(root):
    cfg = dict(version=4, seeds=[-47,-98], budgets=[8,2,4], primary=4,
               arms=["joint","random","weighted","targeted"], development={"n":32})
    groups = cohort.generate("development", -4202, 32)
    batch = cohort.Batch(groups)
    good = domain.table()
    bad = domain.table()
    bad[0][domain.ARM] = (0, domain.WAIT)
    programs = [encode(good), encode(bad)]
    blocks = [batch.score(table)[1].tobytes() for table in (good, bad)]
    (root / "reference.cpt").write_bytes(programs[0])
    (root / "start.json").write_text(json.dumps(dict(mode="development", config=cfg)))
    (root / "development.json.gz").write_bytes(gzip.compress(json.dumps(groups).encode()))
    (root / "scores.json.gz").write_bytes(gzip.compress(b"{}"))
    for seed in cfg["seeds"]:
        folder = root / str(seed)
        folder.mkdir()
        (folder / "checkpoint.json").write_text(json.dumps(dict(seed=seed)))
        choices = [(budget == 4) ^ (arm == "weighted")
                   for budget in cfg["budgets"] for arm in cfg["arms"]]
        (folder / "models.bin").write_bytes(b"".join(programs[k] for k in choices))
        (folder / "cases.gz").write_bytes(gzip.compress(b"".join(blocks[k] for k in choices)))
    files = {p.relative_to(root).as_posix(): parity.digest(p) for p in root.rglob("*") if p.is_file()}
    (root / "receipt.json").write_text(json.dumps(dict(sha256=files)))
    return cfg, groups


class NativeFocus(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg, self.groups = fixture(self.root)

    def test_seal_and_archive(self):
        cfg, mode, groups = native.sealed(self.root)
        self.assertEqual((cfg, mode, groups), (self.cfg, "development", self.groups))
        with TemporaryDirectory() as folder:
            selected = native.collect(self.root, cfg, len(groups), Path(folder))
            self.assertEqual(len(selected), 2)
            aliases = [(x["seed"], x["budget"], x["arm"])
                       for path, records in selected.values() for x in records]
            self.assertCountEqual(aliases, [(s,b,a) for s in cfg["seeds"]
                                            for b in native.BUDGETS for a in native.ARMS])
        path = self.root / "-98/cases.gz"
        raw = bytearray(gzip.decompress(path.read_bytes()))
        raw[0] ^= 1
        path.write_bytes(gzip.compress(raw))
        with self.assertRaisesRegex(ValueError, "seal mismatch"):
            native.sealed(self.root)
        with TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, "inconsistent"):
            native.collect(self.root, cfg, len(groups), Path(folder))

    def test_chunked_native_records(self):
        table = (self.root / "reference.cpt").read_bytes()
        rows = parity.cells(table)
        raw, _ = native.v2.streams(self.groups, list(range(13)))
        events = np.frombuffer(raw, dtype=np.uint8)
        output = parity.reference(rows, raw)
        truth = np.frombuffer(output[1::2], dtype=np.uint8)
        ends = np.cumsum([1 + len(w) for g in self.groups for w in g["words"]])
        starts = np.r_[1, 1+ends[:-1]]
        traces = self.root / "canonical", self.root / "rendered"
        for path in traces:
            path.write_bytes(output)
        archive = self.root / "cases"
        archive.write_bytes(cohort.Batch(self.groups).score(rows)[1].tobytes())

        def compare():
            with patch.object(native, "CHUNK", 17):
                return native.check_traces(table, traces, archive, events, truth, starts, ends)

        self.assertEqual(compare(), parity.digest(traces[0]))
        for path in (*traces, archive):
            data = path.read_bytes()
            path.write_bytes(data[:-2] + bytes([data[-2] ^ 1, data[-1]]))
            with self.assertRaises(ValueError):
                compare()
            path.write_bytes(data + b"x")
            with self.assertRaisesRegex(ValueError, "trailing data"):
                compare()
            path.write_bytes(data)
