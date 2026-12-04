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
    if variant == "truncated":
        # Keep CRCs valid on the shortened tail to exercise the decoder check.
        chunks[-3:-1] = [png._chunk(b"IDAT", tail[:4])]
    return original, prefix + b"".join(chunks) + end, cut, tail[0] & 7


class HuffmanSuffix(unittest.TestCase):
    def test_exact_filtered_rows_and_rejections(self):
        for strategy in (zlib.Z_FIXED, zlib.Z_DEFAULT_STRATEGY):
            for variant in ("internal", "literal", "external", "table", "boundary", "truncated"):
                with self.subTest(strategy=strategy, variant=variant):
                    original, damaged, cut, _ = fixture(97, 80, 3, 11803, strategy, variant)
                    result = stored.recover_huffman(damaged)
                    if variant in ("external", "table", "boundary", "truncated"):
                        self.assertIn(result["rejection"], {
                            "external": {"huffman-decode-or-unknown-history"},
                            "table": {"huffman-boundary-or-crc"},
                            "boundary": {"huffman-boundary-or-crc"},
                            "truncated": {"huffman-decode-or-unknown-history", "huffman-length-or-end"},
                        }[variant])
                        continue
                    stream = lambda data: b"".join(c.data for c in png._parse_chunks(data)[0] if c.kind == b"IDAT")
                    first, last = result["rows"]
                    self.assertGreater(first, cut)
                    self.assertEqual(last, 80)
                    self.assertEqual(zlib.decompress(stream(result["png"])),
                                     zlib.decompress(stream(original))[first * 292:])
                    self.assertFalse(result["source_adler32_verified"])
                    self.assertEqual(result["final_block"]["initial_history_bytes"], 0)

    def test_fixture_block_types_and_baseline(self):
        for strategy, expected in ((zlib.Z_FIXED, 3), (zlib.Z_DEFAULT_STRATEGY, 5)):
            original, damaged, _, flags = fixture(97, 80, 3, 11803, strategy)
            self.assertEqual(flags, expected)
            self.assertTrue(png.validate(original)["valid"])
            self.assertIn("rejection", stored.recover(damaged))
