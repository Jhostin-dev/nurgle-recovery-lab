"""Export complete rows backed by an uninterrupted original IDAT prefix."""

import struct
import zlib
from pathlib import Path

from . import png_file as png

MAX_IMAGE = 16 * 1024 * 1024
MAX_IDATS = 4096


def recover(path: Path) -> dict:
    empty = {"artifacts": []}
    length = path.stat().st_size
    if not 45 <= length <= png.MAX_FILE:
        return empty
    with path.open("rb") as stream:
        raw = stream.read(min(length + 1, png.MAX_FILE + 1))
    if len(raw) != length or raw[:16] != png.SIGNATURE + b"\0\0\0\rIHDR":
        return empty
    if len(raw) < 45 or raw[37:41] != b"IDAT":
        return empty
    header = raw[16:29]
    if not png._plausible_ihdr(header) or zlib.crc32(raw[12:29]) != int.from_bytes(raw[29:33], "big"):
        return empty
    channels = {0: 1, 2: 3, 4: 2, 6: 4}.get(header[9])
    if channels is None:
        return empty
    width, height = struct.unpack_from(">II", header)
    stride = width * channels + 1
    expected = stride * height
    if expected > MAX_IMAGE:
        return empty
    decoder = zlib.decompressobj()
    filtered = bytearray()
    ranges = []
    pos = 33
    view = memoryview(raw)
    for _ in range(MAX_IDATS):
        if pos + 12 > len(raw) or raw[pos + 4:pos + 8] != b"IDAT":
            break
        start = pos + 8
        size = struct.unpack_from(">I", raw, pos)[0]
        end = start + size
        if size > png.MAX_CHUNK or end + 4 > len(raw):
            break
        if zlib.crc32(view[pos + 4:end]) != struct.unpack_from(">I", raw, end)[0]:
            break
        try:
            filtered.extend(decoder.decompress(view[start:end], expected + 1 - len(filtered)))
        except zlib.error:
            return empty
        if decoder.eof or decoder.unconsumed_tail or len(filtered) >= expected:
            return empty
        ranges.append([start, end])
        pos = end + 4
    rows = len(filtered) // stride
    if not rows or max(filtered[:rows * stride:stride]) > 4:
        return empty
    # Retain filter bytes and every prior row required by Up/Average/Paeth.
    # The prefix starts at row zero, so no predictor state is synthesized.
    del filtered[rows * stride:]
    compressed = zlib.compress(filtered)
    cropped_header = struct.pack(">II", width, rows) + header[8:]
    rebuilt = (png.SIGNATURE + png._chunk(b"IHDR", cropped_header)
               + png._chunk(b"IDAT", compressed) + png._chunk(b"IEND", b""))
    return {"artifacts": [{
        "filename": path.stem + "-crc-prefix.png", "extension": ".png", "data": rebuilt,
        "content_units": [f"{width}x{rows}"], "source_ranges": ranges,
        "source_bytes_verified": sum(end - start for start, end in ranges),
        "structurally_valid": True, "readable": True,
        "evidence": {"crc_backed_rows": rows, "source_row_range": [0, rows],
                     "source_adler32_verified": False, "full_pixel_content": False,
                     "pixel_data_verification": "original-idat-prefix-crc32",
                     "metadata_retained": ["IHDR pixel format and width"]},
        "note": "Cropped prefix from contiguous original IDAT payloads with matching CRCs. "
                "Source Adler-32 and original-file identity are unverified. Ancillary metadata is omitted.",
    }]}
