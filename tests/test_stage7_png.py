import random
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from nurgle_recovery_lab.recovery import png_file as png


class PngBoundaries(unittest.TestCase):
    def test_consecutive_idats_with_damaged_crcs_preserve_rows(self):
        for seed in (7717, 8821, 9931):
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as root:
                rng = random.Random(seed)
                pixels = rng.randbytes(24)
                header = struct.pack(">IIBBBBB", 8, 1, 8, 2, 0, 0, 0)
                compressed = zlib.compress(b"\0" + pixels)
                parts = [png._chunk(b"IDAT", compressed[a:b]) for a, b in ((0, 8), (8, 16), (16, len(compressed)))]
                parts[:2] = [part[:-4] + bytes(x ^ 255 for x in part[-4:]) for part in parts[:2]]
                raw = png.SIGNATURE + png._chunk(b"IHDR", header) + b"".join(parts) + png._chunk(b"IEND", b"")
                path = Path(root) / "probe.png"
                path.write_bytes(raw)
                recovered, = png.recover(path)["artifacts"]
                chunks, _, _ = png._parse_chunks(recovered["data"])
                self.assertEqual(zlib.decompress(b"".join(c.data for c in chunks if c.kind == b"IDAT")), b"\0" + pixels)
                self.assertTrue(recovered["evidence"]["zlib_stream_verified"])
                self.assertEqual(path.read_bytes(), raw)

    def test_extra_decoded_bytes_fail_structure_validation(self):
        header = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
        data = png.SIGNATURE + png._chunk(b"IHDR", header) + png._chunk(b"IDAT", zlib.compress(b"\0abc")) + png._chunk(b"IEND", b"")
        self.assertFalse(png.validate(data)["valid"])
