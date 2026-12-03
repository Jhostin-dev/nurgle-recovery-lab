import random
import string
import unittest

from nurgle_recovery_lab.recovery.pdf_file import _line_fragments


class PdfFragments(unittest.TestCase):
    def test_seeded_literals_and_source_positions(self):
        for seed in (701, 1907, 2311):
            rng = random.Random(seed)
            parts = [bytes(rng.choices(string.ascii_letters.encode(), k=17)) for _ in range(4)]
            data = b"\r\n".join(b"BT /R3 11 Tf -2.5 4 Td (" + p + b") Tj ET" for p in parts)
            artifact = _line_fragments(data, "probe")
            self.assertEqual(artifact["data"], b"\n".join(parts))
            self.assertEqual([data[a:b] for a, b in artifact["source_ranges"]], parts)
            self.assertEqual(artifact["source_bytes_verified"], 0)

    def test_incomplete_operators_and_comments(self):
        data = b"% BT (metadata) Tj ET\nBT (broken) Tj\nBT (invalid) TjX ET\nBT (nested(x)) Tj ET"
        self.assertIsNone(_line_fragments(data, "probe"))
