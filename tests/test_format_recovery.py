import json
import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path

from nurgle_recovery_lab.recovery import pdf_file, png_file, zip_file


def png_chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def simple_png():
    width, height = 2, 2
    rows = [b"\x00\x12\x34\x56\x78\x9a\xbc", b"\x00\xde\xf0\x11\x22\x33\x44"]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + png_chunk(b"IDAT", zlib.compress(b"".join(rows))) + png_chunk(b"IEND", b"")


def multi_idat_png():
    width, height = 8, 4
    raw = b"".join(b"\x00" + bytes((x * 13 + y * 17 + c * 41) % 256 for x in range(width) for c in range(3)) for y in range(height))
    compressed = zlib.compress(raw)
    split = len(compressed) // 2
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + png_chunk(b"IDAT", compressed[:split]) + png_chunk(b"IDAT", compressed[split:]) + png_chunk(b"IEND", b"")


def pdf_with_flate_text(text, end_operator=b"ET"):
    literal = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("ascii")
    stream = zlib.compress(b"BT /F1 12 Tf 35 760 Td (" + literal + b") Tj " + end_operator + b"\n")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" /Filter /FlateDecode >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n%s\n")
    offsets = [0]
    for number, body in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode("ascii") + body + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(output)


class PngRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_rebuild_repairs_bad_chunk_crc_and_preserves_all_pixel_rows(self):
        original = simple_png()
        damaged = bytearray(original)
        start = 8
        while start < len(damaged):
            length = struct.unpack_from(">I", damaged, start)[0]
            kind = bytes(damaged[start + 4:start + 8])
            if kind == b"IDAT":
                damaged[start + 8 + length] ^= 0x55
                break
            start += length + 12
        path = self.root / "damaged.png"
        path.write_bytes(damaged)
        result = png_file.recover(path)
        self.assertEqual(len(result["artifacts"]), 1)
        artifact = result["artifacts"][0]
        check = png_file.validate(artifact["data"])
        self.assertTrue(check["valid"])
        self.assertEqual(check["decoded_rows"], 2)
        self.assertTrue(artifact["evidence"]["zlib_stream_verified"])
        self.assertTrue(artifact["evidence"]["full_pixel_content"])
        self.assertFalse(artifact["evidence"]["input_container_fully_valid"])
        self.assertEqual(path.read_bytes(), bytes(damaged))

    def test_png_guard_rejects_oversized_header(self):
        data = b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", struct.pack(">IIBBBBB", 50000, 50000, 8, 6, 0, 0, 0)) + png_chunk(b"IEND", b"")
        self.assertFalse(png_file.validate(data)["valid"])

    def test_indexed_png_without_palette_fails_structural_validation(self):
        ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 3, 0, 0, 0)
        data = b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + png_chunk(b"IDAT", zlib.compress(b"\x00\x00")) + png_chunk(b"IEND", b"")
        check = png_file.validate(data)
        self.assertFalse(check["valid"])
        self.assertTrue(any("requires PLTE" in note for note in check["notes"]))

    def test_crc_only_damage_in_one_of_multiple_idat_chunks_keeps_all_pixels(self):
        original = multi_idat_png()
        damaged = bytearray(original)
        pos = 8
        while pos < len(damaged):
            length = struct.unpack_from(">I", damaged, pos)[0]
            kind = bytes(damaged[pos + 4:pos + 8])
            if kind == b"IDAT":
                damaged[pos + 8 + length] ^= 0x01
                break
            pos += length + 12
        path = self.root / "multi-idat-crc.png"
        path.write_bytes(damaged)
        result = png_file.recover(path)
        self.assertEqual(len(result["artifacts"]), 1)
        item = result["artifacts"][0]
        self.assertTrue(item["evidence"]["zlib_stream_verified"])
        self.assertTrue(item["evidence"]["full_pixel_content"])
        self.assertTrue(png_file.validate(item["data"])["valid"])

    def test_damaged_idat_length_is_recovered_using_next_crc_valid_chunk(self):
        original = simple_png()
        damaged = bytearray(original)
        idat_pos = original.index(b"IDAT") - 4
        struct.pack_into(">I", damaged, idat_pos, 0x7FFFFFFF)
        path = self.root / "idat-length.png"
        path.write_bytes(damaged)
        result = png_file.recover(path)
        self.assertEqual(len(result["artifacts"]), 1)
        item = result["artifacts"][0]
        self.assertTrue(item["evidence"]["zlib_stream_verified"])
        self.assertTrue(item["evidence"]["full_pixel_content"])
        self.assertTrue(png_file.validate(item["data"])["valid"])

    def test_plausible_fixed_layout_ihdr_recovers_pixels_with_unverified_geometry(self):
        original = simple_png()
        damaged = bytearray(original)
        struct.pack_into(">I", damaged, 8, 0x7FFFFFFF)
        damaged[12:16] = b"JUNK"
        damaged[29] ^= 0x01
        path = self.root / "ihdr-framing-and-crc-damaged.png"
        path.write_bytes(damaged)

        result = png_file.recover(path)
        self.assertEqual(len(result["artifacts"]), 1)
        artifact = result["artifacts"][0]
        self.assertTrue(png_file.validate(artifact["data"])["valid"])
        self.assertTrue(artifact["evidence"]["zlib_stream_verified"])
        self.assertEqual(artifact["evidence"]["pixel_rows_preserved"], 2)
        self.assertFalse(artifact["evidence"]["ihdr_crc_valid"])
        self.assertFalse(artifact["evidence"]["full_pixel_content"])
        self.assertIn("geometry is not verified", artifact["note"])
        self.assertEqual(path.read_bytes(), bytes(damaged))

    def test_fixed_layout_ihdr_with_impossible_dimensions_is_not_trusted(self):
        damaged = bytearray(simple_png())
        struct.pack_into(">I", damaged, 8, 0x7FFFFFFF)
        damaged[12:16] = b"JUNK"
        struct.pack_into(">I", damaged, 16, 0xFFFFFFFF)
        damaged[29] ^= 0x01
        path = self.root / "ihdr-impossible.png"
        path.write_bytes(damaged)

        result = png_file.recover(path)
        self.assertEqual(result["artifacts"], [])
        self.assertFalse(result["evidence"]["ihdr_crc_valid"])

    def test_corrupt_deflate_stream_can_yield_only_unverified_complete_rows(self):
        import random

        width, height = 32, 128
        rng = random.Random(42)
        raw = b"".join(b"\x00" + bytes(rng.getrandbits(8) for _ in range(width * 3)) for _ in range(height))
        compressed = zlib.compress(raw, 6)
        ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        original = bytearray(png_file.SIGNATURE + png_chunk(b"IHDR", ihdr) + png_chunk(b"IDAT", compressed) + png_chunk(b"IEND", b""))
        data_start = original.index(b"IDAT") + 4
        corrupt_at = data_start + int(len(compressed) * .70)
        original[corrupt_at] ^= 0xFF
        original[corrupt_at + 1] ^= 0xFF
        path = self.root / "partial-deflate.png"
        path.write_bytes(original)
        result = png_file.recover(path)
        self.assertEqual(len(result["artifacts"]), 1)
        item = result["artifacts"][0]
        self.assertGreater(item["evidence"]["pixel_rows_preserved"], 0)
        self.assertLess(item["evidence"]["pixel_rows_preserved"], height)
        self.assertFalse(item["evidence"]["zlib_stream_verified"])
        self.assertEqual(item["evidence"]["pixel_data_verification"], "decoded-prefix-unverified")
        self.assertTrue(png_file.validate(item["data"])["valid"])


class PdfRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_extract_and_rebuild_text_to_new_pdf(self):
        original = pdf_file._build_pdf(["Synthetic recovery line", "Second readable line"])
        self.assertIsNotNone(original)
        damaged = bytearray(original)
        damaged[-5] ^= 1  # damage the EOF marker only; page content remains intact
        path = self.root / "damaged.pdf"
        path.write_bytes(damaged)
        result = pdf_file.recover(path)
        self.assertTrue(any(a["extension"] == ".txt" for a in result["artifacts"]))
        rebuilt = next(a for a in result["artifacts"] if a["extension"] == ".pdf")
        self.assertTrue(pdf_file.validate(rebuilt["data"])["valid"])
        text = next(a for a in result["artifacts"] if a["extension"] == ".txt")["data"].decode("utf-8")
        self.assertIn("Synthetic recovery line", text)
        self.assertIn("Second readable line", text)
        self.assertEqual(path.read_bytes(), bytes(damaged))

    def test_pdfinfo_opens_synthetic_rebuild_when_tool_is_available(self):
        pdfinfo = shutil.which("pdfinfo")
        if not pdfinfo:
            self.skipTest("Poppler pdfinfo is not installed")
        data = pdf_file._build_pdf(["External parser smoke check"])
        path = self.root / "synthetic.pdf"
        path.write_bytes(data)
        completed = subprocess.run([pdfinfo, str(path)], capture_output=True, text=True, timeout=5)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("Pages:", completed.stdout)
        self.assertTrue(pdf_file.external_validate(path)["valid"])

    def test_flate_stream_is_extracted_when_endobj_marker_is_damaged(self):
        data = pdf_with_flate_text("Verified Flate stream text")
        stream_object = data.find(b"4 0 obj")
        marker = data.find(b"endobj", stream_object)
        damaged = data[:marker] + b"xxxxxx" + data[marker + 6:]
        path = self.root / "damaged-endobj.pdf"
        path.write_bytes(damaged)
        result = pdf_file.recover(path)
        text_artifact = next(a for a in result["artifacts"] if a["extension"] == ".txt")
        self.assertIn("Verified Flate stream text", text_artifact["data"].decode("utf-8"))
        stream_object = next(o for o in result["evidence"]["objects"] if o["stream"])
        self.assertTrue(stream_object["stream_length_verified"])
        self.assertFalse(stream_object["complete"])

    def test_unterminated_text_object_salvages_only_explicit_text_operand(self):
        expected = "Authentic text contains ET inside its literal"
        data = pdf_file._build_pdf([expected])
        stream_start = data.find(b"\nstream\n") + len(b"\nstream\n")
        stream_end = data.find(b"endstream", stream_start)
        operator = data.rfind(b"\nET\n", stream_start, stream_end)
        self.assertGreaterEqual(operator, stream_start)
        damaged = data[:operator] + b"\nXX\n" + data[operator + len(b"\nET\n"):]
        path = self.root / "unterminated-text.pdf"
        path.write_bytes(damaged)

        result = pdf_file.recover(path)
        text_artifact = next(a for a in result["artifacts"] if a["extension"] == ".txt")
        self.assertEqual(text_artifact["data"].decode("utf-8"), expected + "\n")
        self.assertTrue(any("Unterminated BT text object" in warning for warning in result["evidence"]["warnings"]))
        self.assertEqual(path.read_bytes(), damaged)

    def test_unterminated_text_object_does_not_salvage_operand_without_tj(self):
        data = pdf_file._build_pdf(["This literal was not shown by a text operator"])
        stream_start = data.find(b"\nstream\n") + len(b"\nstream\n")
        stream_end = data.find(b"endstream", stream_start)
        operator = data.rfind(b"\nET\n", stream_start, stream_end)
        text_show = data.find(b"Tj", stream_start, stream_end)
        self.assertGreaterEqual(operator, stream_start)
        self.assertGreaterEqual(text_show, stream_start)
        damaged = bytearray(data)
        damaged[operator + 1:operator + 3] = b"XX"
        damaged[text_show:text_show + 2] = b"XX"
        path = self.root / "unterminated-no-show.pdf"
        path.write_bytes(damaged)

        result = pdf_file.recover(path)
        self.assertFalse(any(a["extension"] == ".txt" for a in result["artifacts"]))
        self.assertTrue(any("Unterminated BT text object" in warning for warning in result["evidence"]["warnings"]))

    def test_unterminated_text_object_salvages_text_from_flate_stream(self):
        expected = "Flate-compressed authentic text survives a damaged ET operator"
        data = pdf_with_flate_text(expected, end_operator=b"XX")
        path = self.root / "unterminated-flate.pdf"
        path.write_bytes(data)

        result = pdf_file.recover(path)
        text_artifact = next(a for a in result["artifacts"] if a["extension"] == ".txt")
        stream_object = next(obj for obj in result["evidence"]["objects"] if obj["stream"])
        self.assertTrue(stream_object["decoded_stream"])
        self.assertEqual(text_artifact["data"].decode("utf-8"), expected + "\n")


class ZipRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_traversal_names_are_flattened_and_entry_crc_verified(self):
        import zipfile

        path = self.root / "archive.zip"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("../../outside.txt", b"keep this text\n")
        result = zip_file.recover(path)
        self.assertEqual(len(result["artifacts"]), 2)
        item = result["artifacts"][0]
        self.assertEqual(item["data"], b"keep this text\n")
        self.assertNotIn("..", item["filename"])
        self.assertTrue(item["evidence"]["crc32_valid"])
        archive_copy = next(item for item in result["artifacts"] if item["extension"] == ".zip")
        self.assertEqual(archive_copy["data"], path.read_bytes())
        self.assertTrue(archive_copy["evidence"]["all_entry_crcs_valid"])

    def test_archive_and_entry_limits_are_enforced(self):
        import zipfile

        path = self.root / "bomb.zip"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("repetitive.txt", b"A" * (2 * 1024 * 1024))
        result = zip_file.recover(path)
        self.assertEqual(result["artifacts"], [])
        self.assertTrue(any("compression ratio" in item for item in result["evidence"]["warnings"]))

    def test_central_directory_entry_count_is_rejected_before_entry_materialization(self):
        import zipfile

        path = self.root / "many-entries.zip"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
            for index in range(zip_file.MAX_ENTRIES + 1):
                archive.writestr(f"item-{index}.txt", b"")
        result = zip_file.recover(path)
        self.assertEqual(result["artifacts"], [])
        self.assertIn("5,000-entry limit", result["note"])

    def test_central_metadata_recovers_entry_when_local_signature_is_damaged(self):
        import zipfile

        path = self.root / "local-signature.zip"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("reports/readme.txt", b"central metadata recovery text\n")
        damaged = bytearray(path.read_bytes())
        damaged[0] ^= 0x01
        path.write_bytes(damaged)
        result = zip_file.recover(path)
        item = next(a for a in result["artifacts"] if a["data"] == b"central metadata recovery text\n")
        self.assertEqual(item["evidence"]["recovery_source"], "central directory metadata; local header may be damaged")
        self.assertNotIn("reports/", item["filename"])

    def test_orphan_central_record_recovers_entry_when_eocd_and_local_signature_are_damaged(self):
        import zipfile

        path = self.root / "orphan-central.zip"
        content = b"Central metadata survives loss of EOCD and local signature.\n"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("evidence/readme.txt", content)
        complete = path.read_bytes()
        local_only_without_eocd = bytearray(complete[:complete.find(b"PK\x05\x06")])
        local_only_without_eocd[0] ^= 0x01
        path.write_bytes(local_only_without_eocd)

        result = zip_file.recover(path)
        item = next(a for a in result["artifacts"] if a["data"] == content)
        self.assertEqual(item["evidence"]["recovery_source"], "orphan central-directory record; EOCD unavailable")
        self.assertTrue(item["evidence"]["crc32_valid"])
        self.assertNotIn("evidence/", item["filename"])

    def test_orphan_central_record_with_bad_crc_is_not_recovered(self):
        import zipfile

        path = self.root / "orphan-central-bad-crc.zip"
        content = b"This entry's central CRC will be changed.\n"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("evidence/readme.txt", content)
        complete = bytearray(path.read_bytes())
        complete = complete[:complete.find(b"PK\x05\x06")]
        complete[0] ^= 0x01
        central_at = complete.find(b"PK\x01\x02")
        complete[central_at + 16] ^= 0x01
        path.write_bytes(complete)

        result = zip_file.recover(path)
        self.assertFalse(any(a["data"] == content for a in result["artifacts"]))

    def test_local_data_descriptor_entry_recovers_after_central_directory_loss(self):
        import io
        import zipfile

        class NonSeekable(io.BytesIO):
            def seekable(self):
                return False
            def seek(self, *_args, **_kwargs):
                raise io.UnsupportedOperation

        buffer = NonSeekable()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("descriptor.txt", b"streamed ZIP data descriptor content\n")
        complete = buffer.getvalue()
        self.assertTrue(struct.unpack_from("<H", complete, 6)[0] & 0x0008)
        local_only = complete[:complete.find(b"PK\x01\x02")]
        path = self.root / "descriptor-local-only.zip"
        path.write_bytes(local_only)
        result = zip_file.recover(path)
        item = next(a for a in result["artifacts"] if a["data"] == b"streamed ZIP data descriptor content\n")
        self.assertEqual(item["evidence"]["recovery_source"], "local header")
        self.assertTrue(item["evidence"]["crc32_valid"])

    def test_stored_entry_with_unsigned_descriptor_recovers_after_central_directory_loss(self):
        import struct
        import zipfile

        name = b"unsigned-stored.txt"
        content = b"Stored data with an unsigned descriptor remains authentic.\n"
        crc = zlib.crc32(content) & 0xFFFFFFFF
        local = zip_file.LOCAL.pack(
            zip_file.LOCAL_SIGNATURE, 20, 0x0008, zipfile.ZIP_STORED,
            0, 0, 0, 0, 0, len(name), 0,
        )
        # ZIP permits a data descriptor without the optional PK\x07\x08 marker.
        local_only = local + name + content + struct.pack("<III", crc, len(content), len(content))
        path = self.root / "stored-unsigned-descriptor.zip"
        path.write_bytes(local_only)

        result = zip_file.recover(path)
        item = next(a for a in result["artifacts"] if a["data"] == content)
        self.assertEqual(item["evidence"]["recovery_source"], "local header")
        self.assertTrue(item["evidence"]["crc32_valid"])
        self.assertEqual(item["data"], content)

    def test_stored_unsigned_descriptor_with_bad_crc_is_not_recovered(self):
        import struct
        import zipfile

        name = b"damaged.txt"
        content = b"Do not accept this payload when its descriptor CRC is wrong.\n"
        crc = (zlib.crc32(content) ^ 1) & 0xFFFFFFFF
        local = zip_file.LOCAL.pack(
            zip_file.LOCAL_SIGNATURE, 20, 0x0008, zipfile.ZIP_STORED,
            0, 0, 0, 0, 0, len(name), 0,
        )
        local_only = local + name + content + struct.pack("<III", crc, len(content), len(content))
        path = self.root / "stored-unsigned-bad-crc.zip"
        path.write_bytes(local_only)

        result = zip_file.recover(path)
        self.assertEqual(result["artifacts"], [])

    def test_unsigned_descriptor_scan_obeys_explicit_budget(self):
        import zipfile

        content = b"x" * 128
        data = content + struct.pack("<III", zlib.crc32(content), len(content), len(content))
        recovered, scanned = zip_file._read_descriptor(
            data, 0, zipfile.ZIP_STORED, scan_budget=32,
        )
        self.assertIsNone(recovered)
        self.assertEqual(scanned, 32)

    def test_libarchive_independently_opens_verified_archive_when_available(self):
        import zipfile

        path = self.root / "independent.zip"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("entry.txt", b"Independent archive parser test\n")
        result = zip_file.external_validate(path)
        if not result["available"]:
            self.skipTest("tar/libarchive is not installed")
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["listed_entries"], 1)


if __name__ == "__main__":
    unittest.main()

