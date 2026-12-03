import json
import tempfile
import unittest
from pathlib import Path

from nurgle_recovery_lab.recovery.engine import recover_file


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.out = self.root / "recovered"
        self.out.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def write(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_clean_text_preserved_exactly_and_input_untouched(self):
        original = b"Line one\nLine two\n"
        source = self.write("note.txt", original)
        result = recover_file(source, self.out, source)
        self.assertEqual(Path(result["output_path"]).read_bytes(), original)
        self.assertEqual(source.read_bytes(), original)
        self.assertEqual(result["classification"], "RECUPERACI\u00d3N COMPLETA")
        self.assertTrue(result["sha256_matches_reference"])

    def test_text_salvages_printable_fragments_without_fabricated_content(self):
        damaged = self.write("damaged.txt", b"first\n\xff\x00\xfe\nlast\n")
        reference = self.write("reference.txt", b"first\n\xff\x00\xfe\nlast\n")
        result = recover_file(damaged, self.out, reference)
        recovered = Path(result["output_path"]).read_text(encoding="utf-8")
        self.assertIn("first", recovered)
        self.assertIn("last", recovered)
        self.assertNotIn("invented", recovered)
        self.assertTrue(result["structurally_valid"])
        self.assertEqual(result["classification"], "RECUPERACI\u00d3N FUNCIONAL")

    def test_csv_drops_unparseable_row_and_keeps_other_rows(self):
        original = b"name,age\nAnn,17\nBob,18\n"
        damaged_data = original.replace(b"Bob,18", b"\xff\x00bad")
        source = self.write("damaged.csv", damaged_data)
        reference = self.write("reference.csv", original)
        result = recover_file(source, self.out, reference)
        recovered = Path(result["output_path"]).read_text(encoding="utf-8")
        self.assertIn("Ann,17", recovered)
        self.assertNotIn("Bob,18", recovered)
        self.assertTrue(result["structurally_valid"])
        self.assertLess(result["reference_content_recovery_percent"], 100)
        self.assertGreater(result["reference_content_recovery_percent"], 0)

    def test_json_salvages_complete_values_into_valid_array(self):
        original = b'{"id":5,"broken":"keep","other":"safe"}'
        damaged_data = original.replace(b"keep", b"\xffeep")
        source = self.write("damaged.json", damaged_data)
        reference = self.write("reference.json", original)
        result = recover_file(source, self.out, reference)
        recovered = json.loads(Path(result["output_path"]).read_text(encoding="utf-8"))
        self.assertIn("other", recovered)
        self.assertIn("safe", recovered)
        self.assertTrue(result["structurally_valid"])
        self.assertGreater(result["reference_content_recovery_percent"], 0)
        self.assertIn("reconstructed", result["note"])

    def test_json_pair_strategy_preserves_key_value_associations(self):
        from nurgle_recovery_lab.recovery.json_file import recover_object_pairs

        source = self.write("broken.json", b'{"id":5,"bad":"\xff","label":"kept"}')
        result = recover_object_pairs(source)
        self.assertEqual(json.loads(result["data"]), {"id": 5, "label": "kept"})
        self.assertIn("key/value pairs", result["note"])

    def test_reference_is_required_to_claim_full_recovery(self):
        source = self.write("clean.json", b'{"ok":true}')
        result = recover_file(source, self.out)
        self.assertEqual(result["classification"], "RECUPERACI\u00d3N FUNCIONAL")
        self.assertIsNone(result["sha256_matches_reference"])

    def test_existing_output_is_never_overwritten(self):
        source = self.write("safe.txt", b"source")
        output = self.out / "safe.txt"
        output.write_bytes(b"keep-existing")
        with self.assertRaises(FileExistsError):
            recover_file(source, self.out)
        self.assertEqual(output.read_bytes(), b"keep-existing")

    def test_unsupported_format_is_not_labeled_recovered(self):
        source = self.write("image.png", b"not a PNG")
        result = recover_file(source, self.out)
        self.assertFalse(result["supported"])
        self.assertIsNone(result["output_path"])
        self.assertIn("No recovery module", result["note"])


if __name__ == "__main__":
    unittest.main()
