import random
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

from nurgle_recovery_lab.recovery import zip_file


class IncompleteDirectory(unittest.TestCase):
    def test_count_mismatch_preserves_only_matching_stored_payloads(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "probe.zip"
            for seed in (521, 631, 809):
                body = random.Random(seed).randbytes(51)
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr("record.bin", body)
                raw = bytearray(path.read_bytes())
                struct.pack_into("<HH", raw, len(raw) - 14, 2, 2)
                path.write_bytes(raw)
                item, = zip_file.recover(path)["artifacts"]
                self.assertEqual(item["data"], body)
                raw[raw.index(body)] ^= 1
                path.write_bytes(raw)
                self.assertFalse(zip_file.recover(path)["artifacts"])
