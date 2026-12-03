import io
import random
import struct
import unittest
import zipfile

from nurgle_recovery_lab.recovery.zip_file import _local_recovery


class ZipResynchronization(unittest.TestCase):
    def test_bad_stored_extent_cannot_skip_next_crc_verified_entry(self):
        for seed in (7243, 8537, 9631):
            archive = io.BytesIO()
            expected = random.Random(seed).randbytes(80)
            with zipfile.ZipFile(archive, "w") as writer:
                writer.writestr("bad.bin", b"abcd")
                writer.writestr("good.bin", expected)
            raw = bytearray(archive.getvalue())
            struct.pack_into("<II", raw, 18, 120, 120)
            entries = _local_recovery(bytes(raw), [])
            self.assertEqual([(item["evidence"]["entry_name"], item["data"]) for item in entries],
                             [("good.bin", expected)])
