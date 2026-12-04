import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zlib

from nurgle_recovery_lab.recovery import png_file, png_stored_suffix, registry
from test_stage9_png import fixture


class StoredSuffixIntegration(unittest.TestCase):
    def run_case(self, damaged):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "damaged.png"
            source.write_bytes(damaged)
            read_bytes = Path.read_bytes

            def source_only(path):
                self.assertEqual(path, source)
                return read_bytes(path)

            with patch.object(Path, "read_bytes", source_only):
                report = registry.recover_candidates(source, root / "out", sandbox_root=root)
            self.assertEqual(source.read_bytes(), damaged)
            self.assertEqual(report["input_sha256"], hashlib.sha256(damaged).hexdigest())
            suffix = next((c for c in report["candidates"] if c["strategy"] == "png-stored-suffix"), None)
            return report, suffix, Path(suffix["candidate_path"]).read_bytes() if suffix else None

    def test_export_keeps_only_backed_rows_and_coordinates(self):
        _, damaged, rows = fixture(97, 80, 3, 9017)
        report, candidate, crop = self.run_case(damaged)
        self.assertTrue(candidate["format_open_success"])
        self.assertEqual(candidate["classification"], "RECUPERACIÓN PARCIAL")
        self.assertFalse(candidate["container_integrity_verified"])
        self.assertFalse(report["full_recovery_verified"])
        self.assertEqual(candidate["sha256"], hashlib.sha256(crop).hexdigest())
        region = candidate["evidence"]
        self.assertEqual(region["source_row_range"], [45, 80])
        self.assertEqual(region["source_dimensions"], [97, 80])
        self.assertEqual(region["crop_dimensions"], [97, 35])
        self.assertEqual(region["pixel_count"], 97 * 35)
        self.assertFalse(region["source_adler32_verified"])
        self.assertFalse(region["full_pixel_content"])
        expected = b"".join(rows[45:])
        chunks, _, _ = png_file._parse_chunks(crop)
        self.assertEqual(zlib.decompress(b"".join(c.data for c in chunks if c.kind == b"IDAT")), expected)
        self.assertEqual(b"".join(damaged[a:b] for a, b in candidate["source_ranges"]), expected)
        self.assertEqual([item["range"] for item in region["source_crc_intervals"]], candidate["source_ranges"])
        self.assertTrue(all(item["idat_crc32_matches"] for item in region["source_crc_intervals"]))

    def test_complete_checksum_backed_recovery_wins(self):
        original, damaged, _ = fixture(97, 80, 3, 9017)
        first_change = next(i for i, (a, b) in enumerate(zip(original, damaged)) if a != b)
        one_byte_damage = original[:first_change] + damaged[first_change:first_change+1] + original[first_change+1:]
        report, candidate, _ = self.run_case(one_byte_damage)
        self.assertIsNotNone(candidate)
        selected = next(c for c in report["candidates"] if c["selected_best"])
        self.assertNotEqual(selected["strategy"], candidate["strategy"])
        self.assertTrue(selected["evidence"]["full_pixel_content"])

    def test_abstention_and_limits(self):
        for variant in ("header", "zlib", "trailer", "tail", "single"):
            with self.subTest(variant=variant):
                _, damaged, _ = fixture(97, 80, 3, 9021, variant)
                report, candidate, _ = self.run_case(damaged)
                self.assertIn("png-stored-suffix", report["strategies_run"])
                self.assertIsNone(candidate)
        _, damaged, _ = fixture(97, 80, 3, 9021)
        for budget, maximum in (("MAX_BYTES", len(damaged) - 1), ("MAX_RECORDS", 1), ("TIME_BUDGET", 0)):
            with self.subTest(budget=budget), patch.object(png_stored_suffix, budget, maximum):
                self.assertIsNone(self.run_case(damaged)[1])
