import random
import unittest
import zlib

from nurgle_recovery_lab.recovery.pdf_file import _objects


class PdfStreamBounds(unittest.TestCase):
    def test_missing_endobj_does_not_claim_next_objects_stream(self):
        raw = (b"1 0 obj\n<< /Type /Catalog >>\n"
               b"2 0 obj\n<< >>\nstream\nBT (source text) Tj ET\nendstream\nendobj")
        objects, _ = _objects(raw)
        self.assertEqual([(o["number"], o["stream"]) for o in objects], [(1, False), (2, True)])

    def test_unique_indirect_length_delimits_flate_stream(self):
        for seed in (7129, 8219, 9999):
            phrase = f"Recovered sequence {random.Random(seed).randrange(1000000)}"
            payload = zlib.compress(f"BT ({phrase}) Tj ET".encode("ascii"))
            raw = (b"1 0 obj\n<< /Length 8 0 R /Filter /FlateDecode >>\nstream\n" + payload +
                   b"\nendstream\nendobj\n8 0 obj\n" + str(len(payload)).encode() + b"\nendobj")
            objects, _ = _objects(raw)
            self.assertTrue(objects[0]["stream_length_verified"])
            self.assertEqual(objects[0]["text_items"][0][0], phrase)
            objects, _ = _objects(raw + b"\n8 0 obj\n1\nendobj")
            self.assertFalse(objects[0]["stream_length_verified"])
