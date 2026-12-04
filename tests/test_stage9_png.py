import random
import struct
import unittest
import zlib

from nurgle_recovery_lab.recovery import png_file as png, png_stored_suffix as suffix


def fixture(width, height, channels, seed, variant="middle"):
    rng = random.Random(seed)
    stride = width * channels + 1
    rows = [bytes([y % 5]) + rng.randbytes(stride - 1) for y in range(height)]
    cut = height // 2 + 1
    if cut % 5 in (0, 1):
        cut += 2
    groups = [b"".join(rows[a:b]) for a, b in ((0, cut-1), (cut-1, cut), (cut, height))]
    header = struct.pack(">IIBBBBB", width, height, 8, {1: 0, 3: 2, 4: 6}[channels], 0, 0, 0)
    pieces = [b"\x78\x01"]
    for group in groups:
        for offset in range(0, len(group), 60000):
            body = group[offset:offset+60000]
            pieces += [struct.pack("<BHH", 0, len(body), len(body) ^ 65535), body]
    pieces[-2] = b"\x01" + pieces[-2][1:]
    pieces.append(struct.pack(">I", zlib.adler32(b"".join(groups))))
    middle = 2 + 2 * ((len(groups[0]) + 59999) // 60000)
    # Piece indexes refer to the actual file framing, not a recovery hint.
    targets = {"middle": (middle, 0), "header": (middle-1, 1),
               "zlib": (0, 0), "trailer": (len(pieces)-1, 0),
               "tail": (len(pieces)-2, 0)}

    def build(single):
        payloads = [b"".join(pieces)] if single else pieces
        body = b"".join(png._chunk(b"IDAT", piece) for piece in payloads)
        return png.SIGNATURE + png._chunk(b"IHDR", header) + body + png._chunk(b"IEND", b"")

    single = variant == "single"
    original = build(single)
    index, delta = targets.get(variant, targets["middle"])
    preceding = sum(map(len, pieces[:index]))
    at = 41 + preceding + delta + (0 if single else 12 * index)
    damaged = bytearray(original)
    damaged[at] ^= 255
    if variant in ("middle", "single"):
        damaged[at + 2] ^= 127
    if variant in ("trailer", "tail"):
        damaged[41 + sum(map(len, pieces[:middle])) + 12 * middle] ^= 255
    return original, bytes(damaged), rows


class StoredSuffixTests(unittest.TestCase):
    def test_suffix_matches_original_filtered_rows_and_original_ranges(self):
        original, damaged, rows = fixture(97, 80, 3, 9017)
        result = suffix.recover(damaged)
        self.assertTrue(png.validate(original)["valid"])
        self.assertTrue(png.validate(result["png"])["valid"])
        expected = b"".join(rows[result["rows"][0]:])
        self.assertEqual(b"".join(damaged[a:b] for a, b in result["file_ranges"]), expected)
        self.assertEqual(result["rows"], [45, 80])
        chunks, _, _ = png._parse_chunks(result["png"])
        self.assertEqual(zlib.decompress(b"".join(c.data for c in chunks if c.kind == b"IDAT")), expected)
        self.assertFalse(result["source_adler32_verified"])

    def test_controls(self):
        for variant, reason in (("header", "stored-header-unverified"), ("zlib", "zlib-header"),
                                ("single", "zlib-header"), ("tail", "no-intact-suffix"),
                                ("trailer", "terminal-layout")):
            with self.subTest(variant=variant):
                original, damaged, _ = fixture(97, 80, 3, 9021, variant)
                self.assertEqual(suffix.recover(damaged), {"rejection": reason})
                self.assertEqual(suffix.recover(original), {"rejection": "no-damaged-idat"})

    def test_fixed_and_dynamic_blocks_are_outside_the_model(self):
        header = struct.pack(">IIBBBBB", 128, 256, 8, 0, 0, 0, 0)
        rows = (b"\0" + bytes(range(128))) * 256
        for strategy, block_type in ((zlib.Z_FIXED, 1), (zlib.Z_DEFAULT_STRATEGY, 2)):
            with self.subTest(block_type=block_type):
                encoder = zlib.compressobj(6, zlib.DEFLATED, 15, 8, strategy)
                stream = encoder.compress(rows) + encoder.flush()
                self.assertEqual((stream[2] >> 1) & 3, block_type)
                tail = png._chunk(b"IDAT", stream[7:])
                damaged = (png.SIGNATURE + png._chunk(b"IHDR", header) + png._chunk(b"IDAT", stream[:7])
                           + tail[:-5] + bytes([tail[-5] ^ 1]) + tail[-4:] + png._chunk(b"IEND", b""))
                self.assertEqual(suffix.recover(damaged), {"rejection": "unsupported-block-or-length"})
