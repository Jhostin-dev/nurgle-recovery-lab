import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from nurgle_recovery_lab.recovery.registry import _validate_output, recover_candidates


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.input_dir = self.root / "fixtures" / "original"
        self.input_dir.mkdir(parents=True)
        self.output_dir = self.root / "recovered" / "stage3"

    def tearDown(self):
        self.temp.cleanup()

    def test_json_registry_prefers_object_pair_candidate(self):
        source = self.input_dir / "broken.json"
        original = b'{"id":5,"broken":"keep","label":"retained"}'
        source.write_bytes(original.replace(b"keep", b"\xffeep"))
        report = recover_candidates(source, self.output_dir, sandbox_root=self.root)
        best = json.loads(Path(report["best_candidate"]).read_text(encoding="utf-8"))
        self.assertEqual(best, {"id": 5, "label": "retained"})
        self.assertTrue(next(c for c in report["candidates"] if c["selected_best"])["structured_content_preserved"])
        self.assertEqual(source.read_bytes(), original.replace(b"keep", b"\xffeep"))
        self.assertFalse(report["full_recovery_verified"])

    def test_csv_validation_keeps_quoted_newlines_inside_a_record(self):
        valid, readable, _score, units = _validate_output(".csv", b"name,note\nAda,\"first line\nsecond line\"\n", None)
        self.assertTrue(valid)
        self.assertTrue(readable)
        self.assertEqual(units, 4)

    def test_zip_entry_paths_cannot_escape_output_root(self):
        source = self.input_dir / "archive.zip"
        with zipfile.ZipFile(source, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("../../outside.txt", b"salvaged words\n")
        report = recover_candidates(source, self.output_dir, sandbox_root=self.root)
        best = Path(report["best_candidate"])
        self.assertTrue(best.is_relative_to(self.output_dir.resolve()))
        self.assertEqual(best.read_bytes(), b"salvaged words\n")
        self.assertFalse((self.root / "outside.txt").exists())
        self.assertTrue(next(c for c in report["candidates"] if c["selected_best"])["container_integrity_verified"])

    def test_rejects_input_outside_lab_root(self):
        outside = Path(tempfile.gettempdir()) / "not-a-lab-input.txt"
        outside.write_text("temporary", encoding="utf-8")
        try:
            with self.assertRaises(ValueError):
                recover_candidates(outside, self.output_dir, sandbox_root=self.root)
        finally:
            outside.unlink(missing_ok=True)

    def test_rejects_output_path_traversal(self):
        source = self.input_dir / "clean.txt"
        source.write_text("readable sample", encoding="utf-8")
        with self.assertRaises(ValueError):
            recover_candidates(source, self.root / ".." / "outside", sandbox_root=self.root)

    def test_refuses_to_overwrite_prior_recovery_report(self):
        source = self.input_dir / "clean.txt"
        source.write_text("readable sample", encoding="utf-8")
        recover_candidates(source, self.output_dir, sandbox_root=self.root)
        with self.assertRaises(FileExistsError):
            recover_candidates(source, self.output_dir, sandbox_root=self.root)


if __name__ == "__main__":
    unittest.main()
