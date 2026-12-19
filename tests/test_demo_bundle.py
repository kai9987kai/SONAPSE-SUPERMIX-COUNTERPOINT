"""Offline assets must reproduce from the seal and survive invalid rebuilds."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from counterpoint.io import ROOT, digest, index, packed, save
from tools.publish_local_v2 import bundle


class DemoBundle(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name) / "campaign"
        self.demo = Path(tmp.name) / "demo"
        self.demo.mkdir()
        for asset in ("live-data.js", "challenge-data.js"):
            (self.demo / asset).write_bytes(b"previous " + asset.encode())
        self.before = index(self.demo)

    def fixture(self, mode="locked", version=2):
        cfg = dict(version=version, seeds=[], budgets=[16], primary=16, gate={})
        save(self.run_dir / "start.json", dict(config=cfg, mode=mode))
        (self.run_dir / "reference.cpt").write_bytes(b"fixture")
        (self.run_dir / "locked.json.gz").write_bytes(packed([]))
        save(self.run_dir / "selection.json", {"winner": "predictive"})
        save(self.run_dir / "contrast.json", {})
        save(self.run_dir / "scores.json", {})
        self.seal()

    def seal(self):
        save(self.run_dir / "receipt.json", {"sha256": index(self.run_dir, ("receipt.json",))})

    def test_archived_assets_rebuild_exactly(self):
        bundle(ROOT / "runs/v2", self.demo)
        self.assertEqual(index(self.demo), {k: digest(ROOT / "demo" / k) for k in self.before})

    def test_reject_other_campaigns_before_writing(self):
        for mode, version in (("development", 2), ("locked", 1)):
            with self.subTest(mode=mode, version=version):
                self.fixture(mode, version)
                with self.assertRaisesRegex(ValueError, "locked v2"):
                    bundle(self.run_dir, self.demo)
                self.assertEqual(index(self.demo), self.before)

    def test_never_write_inside_seal(self):
        self.fixture()
        before = index(self.run_dir)
        for target in (self.run_dir, self.demo / ".." / "campaign" / "output"):
            with self.assertRaisesRegex(ValueError, "outside"):
                bundle(self.run_dir, target)
        self.assertEqual(index(self.run_dir), before)

    def test_corruption_and_late_report_failure_preserve_both_assets(self):
        self.fixture()
        (self.run_dir / "scores.json").write_bytes(b'{"bad":NaN}')
        with self.assertRaisesRegex(ValueError, "receipt mismatch"):
            bundle(self.run_dir, self.demo)
        self.assertEqual(index(self.demo), self.before)
        self.seal()  # Even a digest-valid report can fail strict JSON encoding.
        with self.assertRaises(ValueError):
            bundle(self.run_dir, self.demo)
        self.assertEqual(index(self.demo), self.before)
