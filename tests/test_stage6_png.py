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


class MultiIdatAndCrcRepairTests(unittest.TestCase):
    def _multi_idat_probe(self, seed: int = 9011) -> tuple[bytes, int, int]:
        rng = random.Random(seed)
        width, height = 24, 18
        rows = b"".join(b"\0" + rng.randbytes(width * 3) for _ in range(height))
        compressed = zlib.compress(rows, 9)
        cuts = [len(compressed) * i // 3 for i in range(4)]
        idats = b"".join(png._chunk(b"IDAT", compressed[cuts[i]:cuts[i + 1]]) for i in range(3))
        header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        return png.SIGNATURE + png._chunk(b"IHDR", header) + idats + png._chunk(b"IEND", b""), width, height

    def test_multi_idat_recovers_single_byte_ihdr_and_iiat_type_and_idat_body_via_crc(self):
        reference, width, height = self._multi_idat_probe()
        damaged = bytearray(reference)
        # 1) Corrupt 1 byte inside IHDR width so dimensions become impossible unless CRC-repaired
        damaged[16] = 0x55
        # 2) Corrupt 1st IDAT type 'IDAT' -> 'IIAT'
        first_idat = reference.index(b"IDAT")
        damaged[first_idat + 1] = ord("I")
        # 3) Corrupt 1 byte inside 2nd IDAT body while keeping its CRC intact
        second_idat = reference.index(b"IDAT", first_idat + 4)
        damaged[second_idat + 10] ^= 0x3C

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "multi-crc.png"
            path.write_bytes(damaged)
            result = png.recover(path)
            self.assertEqual(len(result["artifacts"]), 1)
            artifact = result["artifacts"][0]
            self.assertTrue(png.validate(artifact["data"])["valid"])
            self.assertEqual(artifact["content_units"], [f"{width}x{height}"])
            self.assertTrue(artifact["evidence"]["ihdr_crc_valid"])
            self.assertTrue(artifact["evidence"]["zlib_stream_verified"])
            self.assertTrue(artifact["evidence"]["full_pixel_content"])
            self.assertFalse(artifact["evidence"]["input_container_fully_valid"])
            self.assertIn(16, artifact["evidence"]["corrected_offsets"])
            self.assertIn(second_idat + 10, artifact["evidence"]["corrected_offsets"])
            self.assertEqual(path.read_bytes(), bytes(damaged))

    def test_two_byte_ihdr_body_damage_is_rejected_without_guessing(self):
        reference, _, _ = self._multi_idat_probe()
        damaged = bytearray(reference)
        damaged[16] = 0x55
        damaged[20] = 0x55
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "two-byte-ihdr.png"
            path.write_bytes(damaged)
            result = png.recover(path)
            self.assertEqual(result["artifacts"], [])
            self.assertFalse(result["evidence"]["ihdr_crc_valid"])

    def test_single_byte_crc_repair_rejects_unchanged_or_corrupt_multi_byte(self):
        payload = b"synthetic-chunk-payload"
        crc = zlib.crc32(b"IDAT" + payload) & 0xFFFFFFFF
        self.assertIsNone(png._repair_single_byte_crc32(b"IDAT", payload, crc))
        two_bad = bytearray(payload)
        two_bad[0] ^= 1
        two_bad[5] ^= 2
        self.assertIsNone(png._repair_single_byte_crc32(b"IDAT", bytes(two_bad), crc))
