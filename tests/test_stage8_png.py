import random
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from nurgle_recovery_lab.recovery.registry import recover_candidates


def fixture(width, height, channels, prefix_rows, seed, level, split):
    rng = random.Random(seed)
    stride = width * channels
    # All five filters occur. An independent decoder checks their inverse.
    scanlines = b"".join(bytes([i % 5]) + rng.randbytes(stride) for i in range(height))
    encoder = zlib.compressobj(level)
    cut = prefix_rows * (stride + 1)
    first = encoder.compress(scanlines[:cut]) + encoder.flush(zlib.Z_SYNC_FLUSH)
    tail = encoder.compress(scanlines[cut:]) + encoder.flush()
    tail_bad = bytes([tail[0] | 6]) + tail[1:]  # reserved DEFLATE block type
    color = {1: 0, 3: 2, 4: 6}[channels]
    header = struct.pack(">IIBBBBB", width, height, 8, color, 0, 0, 0)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    prefix = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
    if split:
        prefix += chunk(b"IDAT", first[:len(first)//2]) + chunk(b"IDAT", first[len(first)//2:])
        original = prefix + chunk(b"IDAT", tail) + chunk(b"IEND", b"")
        target = len(prefix) + 8
    else:
        original = prefix + chunk(b"IDAT", first + tail) + chunk(b"IEND", b"")
        target = len(prefix) + 8 + len(first)
    damaged = original[:target] + tail_bad[:1] + original[target+1:]
    return original, damaged


class TrustedRows(unittest.TestCase):
    def test_crc_backed_prefix_and_geometry_controls(self):
        original, damaged = fixture(300, 220, 3, 100, 8101, 6, True)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "probe.png"
            source.write_bytes(damaged)
            report = recover_candidates(source, root / "out", sandbox_root=root)
            best = next(a for a in report["candidates"] if a["selected_best"])
            self.assertEqual(best["evidence"]["crc_backed_rows"], 100)
            self.assertFalse(best["evidence"]["source_adler32_verified"])
            self.assertEqual(source.read_bytes(), damaged)
            for i, changed in enumerate((original, damaged[:16] + bytes([damaged[16] ^ 1]) + damaged[17:],
                                         damaged[:41] + bytes([damaged[41] ^ 1]) + damaged[42:])):
                source.write_bytes(changed)
                report = recover_candidates(source, root / f"control-{i}", sandbox_root=root)
                self.assertFalse(any("crc_backed_rows" in a["evidence"] for a in report["candidates"]))
