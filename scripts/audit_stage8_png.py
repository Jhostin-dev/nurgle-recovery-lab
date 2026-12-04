"""Classify historical mutations at reference offsets for laboratory diagnosis."""

import argparse
import json
import struct
import zlib
from collections import Counter
from pathlib import Path

from nurgle_recovery_lab.recovery import png_file as png
from run_stage8_png import historical


def audit(lab):
    groups = {}
    for _, ref, damaged, readable in historical(lab):
        original, raw = ref.read_bytes(), damaged.read_bytes()
        chunks, _, _ = png._parse_chunks(original)
        idats = [chunk for chunk in chunks if chunk.kind == b"IDAT"]
        group = groups.setdefault(ref.name, {
            "dimensions": struct.unpack_from(">II", original, 16),
            "bytes": len(original), "idats": len(idats), "counts": Counter(),
        })
        counts = group["counts"]
        counts["trials"] += 1
        counts["readable"] += readable
        counts["signature_changed"] += raw[:8] != png.SIGNATURE
        counts["ihdr_payload_changed"] += raw[16:29] != original[16:29]
        counts["chunk_length_changed"] += any(raw[c.start:c.start+4] != original[c.start:c.start+4] for c in chunks)
        counts["chunk_type_changed"] += any(raw[c.start+4:c.start+8] != c.kind for c in chunks)
        counts["chunk_crc_field_changed"] += any(raw[c.end-4:c.end] != original[c.end-4:c.end] for c in chunks)
        counts["first_idat_unchanged"] += raw[idats[0].start:idats[0].end] == original[idats[0].start:idats[0].end]
        stream = b"".join(raw[c.start+8:c.end-4] for c in idats)
        pristine = b"".join(c.data for c in idats)
        counts["zlib_header_changed"] += stream[:2] != pristine[:2]
        counts["deflate_bytes_changed"] += stream[2:-4] != pristine[2:-4]
        counts["adler_field_changed"] += stream[-4:] != pristine[-4:]
        parsed, _, _ = png._parse_chunks(raw)
        counts["no_crc_supported_geometry"] += not (
            parsed and parsed[0].kind == b"IHDR" and parsed[0].crc_valid and png._plausible_ihdr(parsed[0].data)
        )
        # Reference offsets are used only to isolate compressed damage from framing damage.
        cmf, flg = stream[:2]
        if cmf & 15 != 8 or cmf >> 4 > 7 or (cmf * 256 + flg) % 31 or flg & 32:
            counts["invalid_zlib_header"] += 1
            continue
        decoder = zlib.decompressobj(-15)
        try:
            pixels = decoder.decompress(stream[2:-4], 1024 * 1024)
        except zlib.error:
            counts["deflate_decode_error"] += 1
            continue
        if not decoder.eof or decoder.unused_data:
            counts["deflate_boundary_invalid"] += 1
            continue
        counts["adler_mismatch_after_decode"] += zlib.adler32(pixels) != int.from_bytes(stream[-4:], "big")
        w, h = group["dimensions"]
        # All four historical references are eight-bit RGB.
        stride = w * 3 + 1
        counts["decoded_size_mismatch"] += len(pixels) != stride * h
        counts["invalid_filter_at_reference_stride"] += any(v > 4 for v in pixels[::stride])
    return groups


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf8") as file:
        json.dump(audit(args.lab.resolve()), file, indent=2)
        file.write("\n")
