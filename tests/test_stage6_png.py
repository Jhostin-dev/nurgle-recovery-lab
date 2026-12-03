import random
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from nurgle_recovery_lab.recovery import png_file as png, png_single_idat


class SingleIdatTests(unittest.TestCase):
    def test_independent_rgb_probes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "probe.png"
            for seed in (4019, 5351, 6619):
                rng = random.Random(seed)
                width, height = rng.randrange(4, 13), rng.randrange(3, 11)
                rows = b"".join(b"\0" + rng.randbytes(width * 3) for _ in range(height))
                header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
                reference = png.SIGNATURE + png._chunk(b"IHDR", header) + png._chunk(b"IDAT", zlib.compress(rows)) + png._chunk(b"IEND", b"")
                damaged = bytearray(reference)
                damaged[19] ^= 1
                damaged[34] ^= 4
                path.write_bytes(damaged)
                artifact, = png_single_idat.recover(path)["artifacts"]
                self.assertEqual(artifact["data"], reference)
                self.assertEqual(artifact["evidence"]["corrected_header_offsets"], [19])
                self.assertEqual(path.read_bytes(), damaged)
                damaged[44] ^= 1
                path.write_bytes(damaged)
                self.assertFalse(png_single_idat.recover(path)["artifacts"])
