from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from counterpoint.io import cohort, digest, packed, unpack, write


class Archive(unittest.TestCase):
    def test_resume_uses_cached_groups_and_detects_corruption(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            original = cohort(path, "dev")
            with patch("counterpoint.io.generate", side_effect=AssertionError("regeneration")):
                self.assertEqual(original, cohort(path, "dev"))
            f = path / "dev.json.gz"
            write(f, packed(unpack(f)[:-1]))
            with self.assertRaisesRegex(ValueError, "changed cached"):
                cohort(path, "dev")
            write(path / "dev.sha256", digest(f).encode())
            with self.assertRaisesRegex(ValueError, "frozen design"):
                cohort(path, "dev", readonly=True)

    def test_recurrent_serialization_and_causality(self):
        from counterpoint import recurrent as r
        r.torch.set_num_threads(1)
        r.torch.manual_seed(42)
        model = r.Student(12).eval()
        seq = [bytes([1, 9]), bytes([1, 9, 8, 11])]
        self.assertEqual(r.predict(model, seq)[0], r.predict(model, seq)[1][:2])
        self.assertEqual(r.predict(model, seq), r.predict(r.load(r.dump(model, False)), seq))
        self.assertEqual(len(r.dump(model, True)), 1054)
        self.assertEqual(len(r.dump(model, False)), 4102)
        with self.assertRaises(ValueError):
            r.load(r.dump(model, True) + b"!")
