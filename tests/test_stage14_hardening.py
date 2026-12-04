from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from nurgle_recovery_lab import cli
from nurgle_recovery_lab.recovery import csv_file, pdf_file, registry


class WholeCopyRanking(unittest.TestCase):
    def recover(self, name, original, damaged=None):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / name
            reference = root / ("original-" + name)
            reference.write_bytes(original)
            payload = original if damaged is None else damaged
            source.write_bytes(payload)
            report = registry.recover_candidates(source, root / "out", sandbox_root=root)
            self.assertEqual(reference.read_bytes(), original)
            self.assertEqual(source.read_bytes(), payload)
            self.assertFalse(report["full_recovery_verified"])
            return report

    def check_copy_and_damage(self, suffix, original, damage):
        clean = self.recover("sample" + suffix, original)
        repeat = self.recover("sample" + suffix, original)
        summary = lambda report: [(c["sha256"], c["selected_best"]) for c in report["candidates"]]
        self.assertEqual(summary(clean), summary(repeat))
        selected = next(c for c in clean["candidates"] if c["selected_best"])
        self.assertEqual(selected["extension"], suffix)
        self.assertTrue(selected["preferred_whole_input_copy"])
        self.assertEqual(selected["sha256"], clean["input_sha256"])
        confidence = selected["forensic_confidence"]
        self.assertEqual(confidence["scope"], "whole_input_copy")
        self.assertEqual(confidence["integrity_evidence"], {
            ".pdf": "classic_xref_and_stream_checks", ".zip": "zip_member_size_and_crc_checks",
        }[suffix])
        self.assertIsNone(confidence["reference_match"])
        self.assertTrue(any(c["extension"] == ".txt" for c in clean["candidates"]))
        damaged = self.recover("sample" + suffix, original, damage)
        self.assertTrue(any(c["extension"] == ".txt" for c in damaged["candidates"]))
        self.assertFalse(any(c["preferred_whole_input_copy"] for c in damaged["candidates"]))
        self.assertFalse(next(c for c in damaged["candidates"] if c["selected_best"])["input_unchanged_copy"])
        extracted = next(c for c in damaged["candidates"] if c["extension"] == ".txt")
        confidence = extracted["forensic_confidence"]
        self.assertEqual(confidence["scope"], "partial_or_derived")
        self.assertTrue(confidence["readable"])
        self.assertIsNone(confidence["reference_match"])

    def test_pdf_requires_sound_xref_and_keeps_text(self):
        original = pdf_file._build_pdf(["Synthetic field notes for the lab"])
        damaged = original.replace(b"startxref", b"X tartxref")
        self.assertTrue(pdf_file.validate(damaged)["valid"])
        self.check_copy_and_damage(".pdf", original, damaged)
        offset = original.index(b"00000 n")
        bad_offset = original[:offset - 2] + b"0 " + original[offset:]
        report = self.recover("sample.pdf", original, bad_offset)
        self.assertFalse(any(c["preferred_whole_input_copy"] for c in report["candidates"]))

    def test_zip_requires_verified_entries_and_preserves_secondary(self):
        buffer = io.BytesIO()
        with ZipFile(buffer, "w") as archive:
            archive.writestr("notes.txt", b"Synthetic field notes for the lab")
            archive.writestr("other.txt", b"Another source-backed payload")
        original = buffer.getvalue()
        damaged = original.replace(b"Another source-backed payload", b"Xnother source-backed payload")
        self.check_copy_and_damage(".zip", original, damaged)

    def test_cli_passes_json_report_through(self):
        root = Path(registry.__file__).resolve().parents[3]
        work = root / "work"
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as directory:
            lab = Path(directory)
            source = lab / "notes.pdf"
            source.write_bytes(pdf_file._build_pdf(["Synthetic notes"]))
            output = io.StringIO()
            args = ["nrl", "recover", str(source), "--out-dir", str(lab / "out")]
            with patch.object(sys, "argv", args), redirect_stdout(output):
                cli.main()
            report = json.loads(output.getvalue())
            self.assertEqual(json.loads((lab / "out/recovery_report.json").read_text(encoding="utf8")), report)
            self.assertTrue(next(c for c in report["candidates"] if c["selected_best"])["preferred_whole_input_copy"])
        self.assertFalse(lab.exists())


class CsvNulValidation(unittest.TestCase):
    def test_zero_fill_abstains_and_direct_validation_rejects_nul(self):
        raw = bytes(120)
        self.assertEqual(registry._validate_output(".csv", raw, None), (False, False, 0.0, 0))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "erased.csv"
            source.write_bytes(raw)
            report = registry.recover_candidates(source, root / "out", sandbox_root=root)
            self.assertEqual(report["candidates"], [])
            self.assertIsNone(report["best_candidate"])
            self.assertEqual(report["recovery_outcome"], "abstained")
            self.assertEqual(source.read_bytes(), raw)

    def test_preserves_normal_fields_and_salvages_rows_without_nul(self):
        good = b'id,note,extra\r\n0,"a,b\r\nc",\r\n1,,0\r\n'
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "data.csv"
            source.write_bytes(good)
            self.assertEqual(csv_file.recover(source)["data"], good)
            self.assertEqual(registry._validate_output(".csv", good, None)[:2], (True, True))
            damaged = b"id,value\n0,kept\n1,\0lost\n2,\n"
            source.write_bytes(damaged)
            self.assertEqual(csv_file.recover(source)["data"], b"id,value\n0,kept\n2,\n")
