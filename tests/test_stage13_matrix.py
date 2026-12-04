import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "scripts"), *sys.path]):
    import run_stage13_matrix as matrix


class RecoveryMatrixTests(unittest.TestCase):
    def test_replay_is_deterministic_and_checks_exported_sha256(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = Path(directory)
            (lab / "work").mkdir()
            first = lab / "work" / "first"
            rows = matrix.run(lab, first)
            self.assertEqual(len(rows), 36)
            self.assertEqual(len({(r["format"], r["profile"]) for r in rows}), 36)
            second = lab / "work" / "second"
            self.assertEqual(rows, matrix.run(lab, second))
            self.assertEqual((first / "results.json").read_bytes(), (second / "results.json").read_bytes())
            for row in rows:
                root = first / row["format"]
                ref = (root / ("original." + row["format"])).read_bytes()
                damaged = (root / f'{row["profile"]}.{row["format"]}').read_bytes()
                self.assertEqual(hashlib.sha256(ref).hexdigest(), row["reference_sha256"])
                self.assertEqual(hashlib.sha256(damaged).hexdigest(), row["damaged_sha256"])
                self.assertEqual(row["modified_bytes"] == 0, row["profile"] == "clean")
                if row["profile"] == "clean":
                    self.assertTrue(row["any_exact"], row["format"])
                if row["outcome"] == "abstained":
                    self.assertEqual(row["candidates"], [])
                    self.assertFalse(row["selected_exact"])
            with self.assertRaises(FileExistsError):
                matrix.run(lab, first)
            self.assertEqual((first / "results.json").read_bytes(), (second / "results.json").read_bytes())

    def test_readable_nonidentical_artifact_and_report_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "candidate.txt"
            path.write_bytes(b"partial")
            artifact = dict(sha256=matrix.sha256(b"partial"), candidate_path=str(path),
                            selected_best=True, strategy="synthetic", extension=".txt",
                            readable_content=True, format_open_success=True, classification="partial")
            report = dict(candidates=[artifact], strategies_run=["synthetic"])
            result = matrix.assess(report, matrix.sha256(b"partial original"))
            self.assertEqual(result["outcome"], "readable_candidate")
            self.assertFalse(result["any_exact"])
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "recorded SHA-256"):
                matrix.assess(report, matrix.sha256(b"partial original"))
