import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from nurgle_recovery_lab.analyzer import analyze_file


class AnalyzerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_empty_file_has_zero_entropy_and_known_hash(self):
        path = self.write("empty.bin", b"")
        result = analyze_file(path)
        self.assertEqual(result["size_bytes"], 0)
        self.assertEqual(result["entropy_bits_per_byte"], 0.0)
        self.assertEqual(result["sha256"], hashlib.sha256(b"").hexdigest())

    def test_png_magic_and_trailer_check(self):
        path = self.write("broken.png", b"\x89PNG\r\n\x1a\n" + b"test" * 5)
        result = analyze_file(path)
        self.assertEqual(result["detected_type"], "PNG")
        self.assertTrue(any("IEND" in note for note in result["structural_observations"]))

    def test_pdf_signature(self):
        result = analyze_file(self.write("sample.pdf", b"%PDF-1.7\nbody\n%%EOF"))
        self.assertEqual(result["detected_type"], "PDF")
        self.assertEqual(result["structural_observations"], [])

    def test_zip_container_directory_parses(self):
        path = self.root / "sample.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("hello.txt", "hello fixture")
        result = analyze_file(path)
        self.assertEqual(result["detected_type"], "ZIP")
        self.assertEqual(result["structural_observations"], [])

    def test_json_extension_and_syntax(self):
        result = analyze_file(self.write("sample.json", b'{"ok": true}'))
        self.assertEqual(result["probable_type"], "JSON")
        self.assertEqual(result["structural_observations"], [])

    def test_invalid_json_reported(self):
        result = analyze_file(self.write("sample.json", b'{"ok": '))
        self.assertIn("Text/JSON decoding or syntax check failed", result["structural_observations"])

    def test_entropy_distinguishes_repetition(self):
        repeated = analyze_file(self.write("repeat.bin", b"A" * 256))
        diverse = analyze_file(self.write("all.bin", bytes(range(256))))
        self.assertEqual(repeated["entropy_bits_per_byte"], 0.0)
        self.assertEqual(diverse["entropy_bits_per_byte"], 8.0)

    def test_does_not_modify_input(self):
        payload = b"immutable sample"
        path = self.write("input.dat", payload)
        analyze_file(path)
        self.assertEqual(path.read_bytes(), payload)

    def test_invalid_chunk_size(self):
        with self.assertRaises(ValueError):
            analyze_file(self.write("x", b"x"), chunk_size=0)


if __name__ == "__main__":
    unittest.main()
