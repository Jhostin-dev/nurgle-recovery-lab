import random
import struct
import unittest
import zlib

from nurgle_recovery_lab.recovery import png_file as png, png_stored_suffix as stored


def fixture(width, height, channels, seed, strategy, variant="internal"):
    rng = random.Random(seed)
    stride = width * channels + 1
    cut = height // 2 + 2
    if cut % 5 < 2:
        cut += 2
    rows = []
    for y in range(height):
        template = rng.randbytes(16)
        rows.append(bytes([y % 5]) + (template * stride)[:stride - 1])
    previous = b"".join(rows[:cut])
    remaining = b"".join(rows[cut:])
    options = {}
    if variant == "external":
        previous = (remaining[:stride] * cut)
        options["zdict"] = previous[-32768:]
    if variant == "literal":
        options = {}
        strategy = zlib.Z_HUFFMAN_ONLY
    encoder = zlib.compressobj(6, zlib.DEFLATED, -15, 8, strategy, **options)
    tail = encoder.compress(remaining) + encoder.flush()
    pieces = [b"\x78\x01"]
    for start in range(0, len(previous), 60000):
        body = previous[start:start + 60000]
        pieces += [struct.pack("<BHH", 0, len(body), len(body) ^ 65535), body]
    # Split the final compressed block across IDAT records deliberately.
    pieces += [tail[:7], tail[7:], struct.pack(">I", zlib.adler32(remaining, zlib.adler32(previous)))]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, {1: 0, 3: 2, 4: 6}[channels], 0, 0, 0)
    chunks = [png._chunk(b"IDAT", piece) for piece in pieces]
    prefix = png.SIGNATURE + png._chunk(b"IHDR", ihdr)
    end = png._chunk(b"IEND", b"")
    original = prefix + b"".join(chunks) + end
    index = {"boundary": 1, "table": len(chunks)-3}.get(variant, len(chunks)-4)
    chunk = bytearray(chunks[index])
    chunk[8] ^= 0xff
    if index == len(chunks)-4:
        chunk[10] ^= 0x7f
    chunks[index] = bytes(chunk)
    return original, prefix + b"".join(chunks) + end, cut, tail[0] & 7


class HuffmanSuffix(unittest.TestCase):
    def test_fixture_block_types_and_baseline(self):
        for strategy, expected in ((zlib.Z_FIXED, 3), (zlib.Z_DEFAULT_STRATEGY, 5)):
            original, damaged, _, flags = fixture(97, 80, 3, 11803, strategy)
            self.assertEqual(flags, expected)
            self.assertTrue(png.validate(original)["valid"])
            self.assertIn("rejection", stored.recover(damaged))
