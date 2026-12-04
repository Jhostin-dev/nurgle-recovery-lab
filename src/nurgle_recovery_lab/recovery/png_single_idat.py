"""Recover small IHDR/IDAT/IEND images using intact payload checksums."""

import struct
import zlib
from pathlib import Path

from . import png_file as png

LIMIT = 1024 * 1024


def _header(payload: bytes, crc: int) -> bytes | None:
    if zlib.crc32(b"IHDR" + payload) == crc:
        return payload
    # One substituted byte, at most 13 * 255 alternatives. No reference input.
    candidate = bytearray(b"IHDR" + payload)
    result = None
    for i in range(4, len(candidate)):
        original = candidate[i]
        for value in range(256):
            candidate[i] = value
            if zlib.crc32(candidate) == crc:
                if result is not None:
                    return None
                result = bytes(candidate[4:])
        candidate[i] = original
    return result


def recover(path: Path) -> dict:
    empty = {"artifacts": []}
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if not 58 <= len(raw) <= LIMIT or raw[-12:-4] != b"\0\0\0\0IEND":
        return empty
    compressed = raw[41:-16]
    if zlib.crc32(b"IDAT" + compressed) != int.from_bytes(raw[-16:-12], "big"):
        return empty
    header = _header(raw[16:29], int.from_bytes(raw[29:33], "big"))
    if not header or not png._plausible_ihdr(header) or header[9] == 3:
        return empty
    width, height = struct.unpack_from(">II", header)
    channels = {0: 1, 2: 3, 4: 2, 6: 4}[header[9]]
    stride = 1 + width * channels
    size = height * stride
    if height > 4096 or size > LIMIT:
        return empty
    rebuilt = png.SIGNATURE + png._chunk(b"IHDR", header) + png._chunk(b"IDAT", compressed) + png._chunk(b"IEND", b"")
    if rebuilt == raw:
        return empty
    decoder = zlib.decompressobj()
    try:
        decoded = decoder.decompress(compressed, size + 1)
    except zlib.error:
        return empty
    if len(decoded) != size or not decoder.eof or decoder.unused_data or max(decoded[::stride]) > 4:
        return empty
    return {"artifacts": [{
        "filename": path.stem + "-single-idat.png", "extension": ".png", "data": rebuilt,
        "content_units": [f"{width}x{height}"], "source_ranges": [[41, len(raw) - 16]],
        "source_bytes_verified": len(compressed), "structurally_valid": True, "readable": True,
        "evidence": {"zlib_stream_verified": True, "corrected_header_offsets": [
            16 + i for i, value in enumerate(header) if value != raw[16 + i]
        ], "pixel_rows_preserved": height},
        "note": "Single-IDAT reconstruction. IDAT bytes copied verbatim. Header inferred under a single-substitution model and checked against CRC, decoded length and row filters.",
    }]}
