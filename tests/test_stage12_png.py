import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zlib

from nurgle_recovery_lab.recovery import png_file, png_stored_suffix, registry
from test_stage11_png import fixture


STRATEGY = "png-huffman-suffix"


class HuffmanIntegration(unittest.TestCase):
    def recover(self, damaged):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "damaged.png"
            source.write_bytes(damaged)
            read_bytes = Path.read_bytes

            def damaged_only(path):
                self.assertEqual(path, source)
                return read_bytes(path)

            with patch.object(Path, "read_bytes", damaged_only):
                report = registry.recover_candidates(source, root / "out", sandbox_root=root)
            self.assertIn(STRATEGY, report["strategies_run"])
            self.assertFalse(report["full_recovery_verified"])
            self.assertEqual(report["input_sha256"], hashlib.sha256(damaged).hexdigest())
            candidates = [c for c in report["candidates"] if c["strategy"] == STRATEGY]
            self.assertLessEqual(len(candidates), 1)
            candidate = candidates[0] if candidates else None
            crop = Path(candidate["candidate_path"]).read_bytes() if candidate else None
            return report, candidate, crop

    def test_exports_fixed_and_dynamic_with_provenance(self):
        for strategy, kind in ((zlib.Z_FIXED, "fixed"), (zlib.Z_DEFAULT_STRATEGY, "dynamic")):
            with self.subTest(kind=kind):
                original, damaged, _, _ = fixture(97, 80, 3, 11803, strategy)
                _, artifact, crop = self.recover(damaged)
                probe = png_stored_suffix.recover_huffman(damaged)
                self.assertEqual(crop, probe["png"])
                self.assertTrue(artifact["format_open_success"])
                self.assertEqual(artifact["classification"], "RECUPERACIÓN PARCIAL")
                self.assertEqual(artifact["sha256"], hashlib.sha256(crop).hexdigest())
                self.assertFalse(artifact["container_integrity_verified"])
                data = artifact["evidence"]
                self.assertFalse(data["source_adler32_verified"])
                self.assertFalse(data["full_pixel_content"])
                self.assertEqual(data["final_block"]["type"], kind)
                self.assertEqual(data["final_block"]["initial_history_bytes"], 0)
                self.assertEqual(data["source_dimensions"], [97, 80])
                self.assertEqual(data["crop_dimensions"], [97, 35])
                self.assertEqual(data["source_row_range"], [45, 80])
                self.assertEqual(data["vertical_offset"], 45)
                self.assertEqual(data["source_decoded_range"], [45 * 292, 80 * 292])
                self.assertEqual(data["filters"], [row % 5 for row in range(45, 80)])
                self.assertEqual(artifact["source_ranges"], probe["file_ranges"])
                self.assertEqual(data["source_crc_intervals"], [
                    {"range": span, "idat_crc32_matches": True} for span in probe["file_ranges"]
                ])
                def scanlines(image):
                    chunks, _, _ = png_file._parse_chunks(image)
                    return zlib.decompress(b"".join(c.data for c in chunks if c.kind == b"IDAT"))
                self.assertEqual(scanlines(crop), scanlines(original)[45 * 292:])

    def test_controls_and_resource_limits(self):
        for variant in ("external", "table", "boundary", "truncated"):
            with self.subTest(variant=variant):
                _, bad, _, _ = fixture(97, 80, 3, 11803, zlib.Z_DEFAULT_STRATEGY, variant)
                self.assertIsNone(self.recover(bad)[1])
        _, bad, _, _ = fixture(97, 80, 3, 11803, zlib.Z_DEFAULT_STRATEGY)
        self.assertLess(len(bad), 80 * 292)
        limits = (("MAX_BYTES", len(bad) - 1, "input-size"), ("MAX_BYTES", len(bad), "output-size"),
                  ("MAX_RECORDS", 1, "unsupported-chunk-layout"), ("TIME_BUDGET", 0, "time-budget"))
        for budget, value, reason in limits:
            with self.subTest(budget=budget, value=value), patch.object(png_stored_suffix, budget, value):
                self.assertEqual(png_stored_suffix.recover_huffman(bad).get("rejection"), reason)
                self.assertIsNone(self.recover(bad)[1])

    def test_complete_candidate_keeps_priority_and_suffix_is_exported(self):
        original, damaged, _, _ = fixture(97, 80, 3, 11803, zlib.Z_FIXED)
        offset = next(i for i, (a, b) in enumerate(zip(original, damaged)) if a != b)
        one_byte = original[:offset] + damaged[offset:offset + 1] + original[offset + 1:]
        report, artifact, crop = self.recover(one_byte)
        self.assertIsNotNone(crop)
        self.assertFalse(artifact["selected_best"])
        selected = next(c for c in report["candidates"] if c["selected_best"])
        self.assertTrue(selected["evidence"]["full_pixel_content"])
