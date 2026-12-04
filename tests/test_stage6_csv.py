import random
import tempfile
import unittest
from pathlib import Path

from nurgle_recovery_lab.recovery.csv_file import recover


class CsvPrefixes(unittest.TestCase):
    def test_copy_only_delimited_fields(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "probe.csv"
            for seed in (191, 3061, 7919):
                rng = random.Random(seed)
                rows = [f"{rng.randrange(100)},tag".encode() for _ in range(3)]
                damaged = b"\n".join(row + b",\xff" for row in rows)
                path.write_bytes(damaged)
                result = recover(path)
                self.assertEqual(result["data"], b"\n".join(rows))
                self.assertEqual([damaged[a:b] for a, b in result["source_ranges"]], rows)
                path.write_bytes(b'"' + damaged)
                self.assertFalse(recover(path)["content_units"])
