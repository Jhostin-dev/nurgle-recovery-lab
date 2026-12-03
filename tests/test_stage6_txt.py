import tempfile
import unittest
from pathlib import Path

from nurgle_recovery_lab.recovery.text_file import recover


class FragmentSeparators(unittest.TestCase):
    def test_retains_source_breaks_and_marks_gaps_inside_lines(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "record.txt"
            path.write_bytes(b"first\r\n\xffsecond\xfethird\xfe\nlast")
            result = recover(path)
            self.assertEqual(result["data"], b"first\r\nsecond\nthird\nlast")
            self.assertEqual(len(result["source_ranges"]), 4)
