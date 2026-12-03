"""Bounded PNG chunk inspection and conservative pixel-preserving rebuilds."""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_FILE = 64 * 1024 * 1024
MAX_CHUNK = 32 * 1024 * 1024
MAX_DECODED = 64 * 1024 * 1024
KNOWN_CHUNKS = (b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"gAMA", b"cHRM", b"sRGB", b"pHYs", b"bKGD", b"tEXt", b"zTXt", b"iTXt")


@dataclass
class Chunk:
    kind: bytes
    data: bytes
    start: int
    end: int
    crc_valid: bool
    framing_valid: bool = True


def _plausible_ihdr(body: bytes) -> bool:
    """Accept only bounded parameters supported by this decoder when IHDR CRC is lost."""
    if len(body) != 13:
        return False
    width, height, depth, color, comp, filt, interlace = struct.unpack(">IIBBBBB", body)
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color)
    expected = (width * channels + 1) * height if channels and width and height else MAX_DECODED + 1
    return bool(
        width and height and width * height <= 100_000_000
        and expected <= MAX_DECODED and depth == 8 and channels is not None
        and comp == 0 and filt == 0 and interlace == 0
    )


def _next_crc_valid_chunk(raw: bytes, after: int) -> tuple[int, bytes, bytes, int] | None:
    """Find a plausible next chunk boundary, requiring its full CRC to validate."""
    best = None
    for kind in KNOWN_CHUNKS:
        found = raw.find(kind, after + 4)
        while found >= 0:
            start = found - 4
            if start >= after and start + 12 <= len(raw):
                length = struct.unpack_from(">I", raw, start)[0]
                end = start + length + 12
                if length <= MAX_CHUNK and end <= len(raw):
                    body = raw[start + 8:start + 8 + length]
                    stored = struct.unpack_from(">I", raw, start + 8 + length)[0]
                    if zlib.crc32(kind + body) & 0xFFFFFFFF == stored and (best is None or start < best[0]):
                        best = (start, kind, body, end)
                        break
            found = raw.find(kind, found + 1)
    return best


def _parse_chunks(raw: bytes) -> tuple[list[Chunk], list[str], bool]:
    if len(raw) > MAX_FILE:
        return [], ["PNG exceeds the 64 MiB input limit"], False
    notes: list[str] = []
    signature_ok = raw.startswith(SIGNATURE)
    pos = 8
    if not signature_ok:
        notes.append("PNG signature damaged; attempting chunk parse at the standard offset")
    chunks: list[Chunk] = []
    resyncs = 0
    while pos + 12 <= len(raw) and len(chunks) < 10000:
        length = struct.unpack_from(">I", raw, pos)[0]
        end = pos + length + 12
        kind = raw[pos + 4:pos + 8]
        # IHDR has a fixed 13-byte payload and is always first. Its CRC can
        # confirm the type/data even when the length or type field was hit.
        if pos == 8 and len(raw) >= 33 and (length != 13 or kind != b"IHDR"):
            body = raw[16:29]
            stored = struct.unpack_from(">I", raw, 29)[0]
            ihdr_crc_valid = zlib.crc32(b"IHDR" + body) & 0xFFFFFFFF == stored
            if ihdr_crc_valid or _plausible_ihdr(body):
                chunks.append(Chunk(b"IHDR", body, 8, 33, ihdr_crc_valid, False))
                if ihdr_crc_valid:
                    notes.append("Recovered IHDR type/length from its fixed layout and valid CRC")
                else:
                    notes.append("Recovered IHDR type/length from its fixed layout; parameters are plausible but its CRC is invalid")
                pos = 33
                continue
        if length <= MAX_CHUNK and end <= len(raw):
            if kind.isalpha() and all(65 <= byte <= 122 for byte in kind):
                body = raw[pos + 8:pos + 8 + length]
                stored = struct.unpack_from(">I", raw, pos + 8 + length)[0]
                valid = (zlib.crc32(kind + body) & 0xFFFFFFFF) == stored
                if kind == b"IDAT" and not valid:
                    following = _next_crc_valid_chunk(raw, pos + 8)
                    if following is not None:
                        next_start = following[0]
                        body_end = next_start - 4
                        if body_end >= pos + 8 and body_end - (pos + 8) <= MAX_CHUNK:
                            recovered_body = raw[pos + 8:body_end]
                            recovered_crc = struct.unpack_from(">I", raw, body_end)[0]
                            recovered_valid = zlib.crc32(b"IDAT" + recovered_body) & 0xFFFFFFFF == recovered_crc
                            chunks.append(Chunk(b"IDAT", recovered_body, pos, next_start, recovered_valid, length == len(recovered_body)))
                            notes.append(f"Recovered IDAT boundary from next CRC-valid chunk at offset {next_start}; IDAT CRC {'valid' if recovered_valid else 'damaged'}")
                            pos = next_start
                            continue
                chunks.append(Chunk(kind, body, pos, end, valid))
                if not valid:
                    notes.append(f"{kind.decode('ascii', 'replace')} chunk CRC mismatch at offset {pos}")
                pos = end
                if kind == b"IEND":
                    if pos != len(raw):
                        notes.append("Bytes follow IEND")
                    break
                continue
        if kind == b"IDAT":
            following = _next_crc_valid_chunk(raw, pos + 8)
            if following is not None:
                next_start = following[0]
                body_end = next_start - 4
                if body_end >= pos + 8 and body_end - (pos + 8) <= MAX_CHUNK:
                    body = raw[pos + 8:body_end]
                    stored = struct.unpack_from(">I", raw, body_end)[0]
                    valid = zlib.crc32(b"IDAT" + body) & 0xFFFFFFFF == stored
                    chunks.append(Chunk(b"IDAT", body, pos, next_start, valid, length == len(body)))
                    notes.append(f"Recovered IDAT length from next CRC-valid chunk at offset {next_start}")
                    pos = next_start
                    continue
        if resyncs >= 100:
            notes.append("PNG resynchronization limit reached")
            break
        candidate = _next_crc_valid_chunk(raw, pos)
        if candidate is None:
            notes.append(f"No CRC-valid chunk found after offset {pos}")
            break
        start, kind, body, end = candidate
        notes.append(f"Skipped damaged bytes [{pos},{start}) while resynchronizing at {kind.decode('ascii')}")
        chunks.append(Chunk(kind, body, start, end, True))
        pos = end
        resyncs += 1
        if kind == b"IEND":
            break
    if not chunks or chunks[0].kind != b"IHDR":
        notes.append("IHDR chunk not found at the beginning of the parsed stream")
    if not any(chunk.kind == b"IEND" for chunk in chunks):
        notes.append("IEND chunk missing")
    return chunks, notes, signature_ok


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c


def _unfilter(raw: bytes, width: int, height: int, bpp: int) -> tuple[list[bytes], list[str]]:
    rowbytes = width * bpp
    rows: list[bytes] = []
    notes: list[str] = []
    previous = bytearray(rowbytes)
    offset = 0
    for row_number in range(height):
        if offset + rowbytes + 1 > len(raw):
            notes.append(f"Only {len(rows)} complete scanlines were decoded; expected {height}")
            break
        filter_type = raw[offset]
        source = raw[offset + 1:offset + 1 + rowbytes]
        offset += rowbytes + 1
        if filter_type > 4:
            notes.append(f"Invalid PNG filter {filter_type} at scanline {row_number}")
            break
        row = bytearray(rowbytes)
        for i, value in enumerate(source):
            left = row[i - bpp] if i >= bpp else 0
            above = previous[i]
            upper_left = previous[i - bpp] if i >= bpp else 0
            if filter_type == 0:
                predictor = 0
            elif filter_type == 1:
                predictor = left
            elif filter_type == 2:
                predictor = above
            elif filter_type == 3:
                predictor = (left + above) // 2
            else:
                predictor = _paeth(left, above, upper_left)
            row[i] = (value + predictor) & 0xFF
        rows.append(bytes(row))
        previous = row
    return rows, notes


def _chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def _make_png(width: int, height: int, ihdr: bytes, rows: list[bytes], palette: bytes | None, transparency: bytes | None) -> bytes:
    output = bytearray(SIGNATURE)
    output.extend(_chunk(b"IHDR", struct.pack(">II", width, height) + ihdr[8:]))
    if palette is not None:
        output.extend(_chunk(b"PLTE", palette))
    if transparency is not None:
        output.extend(_chunk(b"tRNS", transparency))
    filtered = b"".join(b"\x00" + row for row in rows)
    output.extend(_chunk(b"IDAT", zlib.compress(filtered, 9)))
    output.extend(_chunk(b"IEND", b""))
    return bytes(output)


def validate(data: bytes) -> dict:
    chunks, notes, signature_ok = _parse_chunks(data)
    if not signature_ok or not chunks or chunks[0].kind != b"IHDR" or chunks[-1].kind != b"IEND":
        return {"valid": False, "notes": notes, "width": None, "height": None, "decoded_rows": 0}
    ihdr = chunks[0].data
    if len(ihdr) != 13:
        return {"valid": False, "notes": notes + ["IHDR length is not 13"], "width": None, "height": None, "decoded_rows": 0}
    width, height, depth, color, comp, filt, interlace = struct.unpack(">IIBBBBB", ihdr)
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color)
    if not width or not height or width * height > 100_000_000 or depth != 8 or channels is None or comp or filt or interlace:
        return {"valid": False, "notes": notes + ["Unsupported or unsafe IHDR parameters"], "width": width, "height": height, "decoded_rows": 0}
    kinds = [chunk.kind for chunk in chunks]
    structural_notes = []
    if kinds.count(b"IHDR") != 1 or kinds.count(b"IEND") != 1 or kinds.count(b"IDAT") == 0:
        structural_notes.append("PNG requires exactly one IHDR, at least one IDAT, and exactly one IEND")
    if chunks[-1].kind != b"IEND" or chunks[-1].data:
        structural_notes.append("IEND must be the final empty chunk")
    idat_positions = [i for i, kind in enumerate(kinds) if kind == b"IDAT"]
    if idat_positions and idat_positions != list(range(idat_positions[0], idat_positions[-1] + 1)):
        structural_notes.append("IDAT chunks are not consecutive")
    if any(kind not in KNOWN_CHUNKS and 65 <= kind[0] <= 90 for kind in kinds):
        structural_notes.append("Unknown critical PNG chunk")
    palette_chunks = [chunk for chunk in chunks if chunk.kind == b"PLTE"]
    if len(palette_chunks) > 1:
        structural_notes.append("PLTE must not appear more than once")
    if color == 3 and not palette_chunks:
        structural_notes.append("Indexed-color PNG requires PLTE")
    if color in (0, 4) and palette_chunks:
        structural_notes.append("Grayscale PNG must not contain PLTE")
    if palette_chunks and (not palette_chunks[0].data or len(palette_chunks[0].data) > 768 or len(palette_chunks[0].data) % 3):
        structural_notes.append("PLTE length must be 3 to 768 bytes and divisible by three")
    if palette_chunks and idat_positions and kinds.index(b"PLTE") > idat_positions[0]:
        structural_notes.append("PLTE must precede IDAT")
    idat = b"".join(chunk.data for chunk in chunks if chunk.kind == b"IDAT")
    try:
        dec = zlib.decompressobj()
        pixels = dec.decompress(idat, MAX_DECODED + 1)
        if len(pixels) > MAX_DECODED or dec.unconsumed_tail:
            return {"valid": False, "notes": notes + ["Decoded image exceeds safety limit"], "width": width, "height": height, "decoded_rows": 0}
        pixels += dec.flush(MAX_DECODED + 1 - len(pixels))
        if not dec.eof or dec.unused_data:
            raise zlib.error("incomplete or trailing zlib stream")
    except zlib.error as exc:
        return {"valid": False, "notes": notes + [f"IDAT zlib stream invalid: {exc}"], "width": width, "height": height, "decoded_rows": 0}
    rows, row_notes = _unfilter(pixels, width, height, channels)
    framing_notes = [f"{chunk.kind.decode('ascii', 'replace')} chunk framing was reconstructed" for chunk in chunks if not chunk.framing_valid]
    valid = len(rows) == height and not row_notes and all(chunk.crc_valid and chunk.framing_valid for chunk in chunks) and not structural_notes
    return {"valid": valid, "notes": notes + row_notes + structural_notes + framing_notes, "width": width, "height": height, "decoded_rows": len(rows), "pixel_bytes": sum(map(len, rows))}


def recover(path: Path) -> dict:
    raw = path.read_bytes()
    chunks, notes, signature_ok = _parse_chunks(raw)
    evidence = {"signature_valid": signature_ok, "ihdr_crc_valid": bool(chunks and chunks[0].kind == b"IHDR" and chunks[0].crc_valid), "chunks": [], "warnings": notes}
    for chunk in chunks:
        evidence["chunks"].append({"type": chunk.kind.decode("ascii", "replace"), "offset": chunk.start, "length": len(chunk.data), "crc_valid": chunk.crc_valid, "framing_valid": chunk.framing_valid})
    input_check = validate(raw)
    if input_check["valid"]:
        return {"artifacts": [{
            "filename": path.stem + "-verified-copy.png", "extension": ".png", "data": raw,
            "content_units": [f"{input_check['width']}x{input_check['height']}"],
            "source_ranges": [[0, len(raw)]], "source_bytes_verified": len(raw),
            "structurally_valid": True, "readable": True,
            "evidence": {**evidence, "input_validation": input_check, "full_pixel_content": True, "crc32_valid": True},
            "note": "Input PNG passed bounded structural, CRC, zlib and scanline validation; copied without modification.",
        }], "evidence": evidence, "note": "PNG input is already valid and was preserved as a new copy."}
    if not chunks or chunks[0].kind != b"IHDR":
        return {"artifacts": [], "evidence": evidence, "note": "No safe IHDR found; did not guess image dimensions."}
    ihdr = chunks[0].data
    if len(ihdr) != 13:
        return {"artifacts": [], "evidence": evidence, "note": "IHDR is incomplete."}
    width, height, depth, color, comp, filt, interlace = struct.unpack(">IIBBBBB", ihdr)
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color)
    expected = (width * channels + 1) * height if channels and width and height else MAX_DECODED + 1
    if width <= 0 or height <= 0 or width * height > 100_000_000 or expected > MAX_DECODED or depth != 8 or channels is None or comp or filt or interlace:
        return {"artifacts": [], "evidence": evidence, "note": "Unsupported or unsafe PNG image parameters."}
    palette = next((c.data for c in chunks if c.kind == b"PLTE"), None)
    transparency = next((c.data for c in chunks if c.kind == b"tRNS"), None)
    if color == 3 and palette is None:
        return {"artifacts": [], "evidence": evidence, "note": "Indexed PNG lacks a trusted palette."}
    compressed = b"".join(c.data for c in chunks if c.kind == b"IDAT")
    decoded = bytearray()
    stream_ok = False
    stream_failed = False
    try:
        dec = zlib.decompressobj()
        # Smaller feeds keep output from earlier valid DEFLATE blocks available
        # if a later region is corrupt; a single large call can lose that prefix.
        for offset in range(0, len(compressed), 64):
            part = dec.decompress(compressed[offset:offset + 64], MAX_DECODED + 1 - len(decoded))
            decoded.extend(part)
            if len(decoded) > MAX_DECODED:
                raise ValueError("decoded data exceeds safety limit")
            if dec.unused_data:
                stream_failed = True
                evidence["warnings"].append("IDAT has trailing bytes after the zlib stream")
                break
        if dec.unconsumed_tail:
            raise ValueError("zlib output limit reached")
        if not stream_failed:
            decoded.extend(dec.flush(MAX_DECODED + 1 - len(decoded)))
            stream_ok = dec.eof and not dec.unused_data and len(decoded) == expected
    except (zlib.error, ValueError) as exc:
        stream_failed = True
        evidence["warnings"].append(f"IDAT could not be fully verified: {type(exc).__name__}")
    rows, row_notes = _unfilter(bytes(decoded), width, height, channels)
    evidence["warnings"].extend(row_notes)
    if not rows:
        return {"artifacts": [], "evidence": evidence, "note": "No complete scanline could be decoded; no image was synthesized."}
    output_height = len(rows)
    rebuilt = _make_png(width, output_height, ihdr, rows, palette, transparency)
    check = validate(rebuilt)
    if not check["valid"]:
        return {"artifacts": [], "evidence": evidence, "note": "Rebuilt PNG failed independent structural validation."}
    all_crc = all(c.crc_valid and c.framing_valid for c in chunks)
    ihdr_crc_valid = chunks[0].crc_valid
    full_pixels = stream_ok and output_height == height and ihdr_crc_valid
    complete = full_pixels and all_crc and signature_ok
    if complete:
        note = "All chunks, CRCs, zlib checksum and scanlines validated; image pixels were preserved while a canonical PNG structure was written."
    elif full_pixels:
        note = "All pixel rows decoded and zlib checksum validated; damaged signature/chunk checksums or ancillary chunks were reconstructed/dropped."
    elif stream_ok and output_height == height and not ihdr_crc_valid:
        note = "All scanlines decoded under plausible IHDR parameters and the zlib checksum passed, but the IHDR CRC is invalid; pixel geometry is not verified."
    else:
        note = f"Rebuilt a cropped image from {output_height} complete scanlines; later image content is absent and was not invented."
    artifact = {
        "filename": path.stem + "-recovered.png", "extension": ".png", "data": rebuilt,
        "content_units": [f"{width}x{output_height}"], "source_ranges": [],
        "source_bytes_verified": sum(len(c.data) for c in chunks if c.crc_valid),
        "structurally_valid": True, "readable": True,
        "evidence": {**evidence, "output_validation": check, "zlib_stream_verified": stream_ok,
                     "pixel_data_verification": "zlib-integrity-checked" if stream_ok else "decoded-prefix-unverified",
                     "pixel_rows_preserved": output_height, "pixel_rows_expected": height,
                     "full_pixel_content": full_pixels, "input_container_fully_valid": complete},
        "note": note,
    }
    return {"artifacts": [artifact], "evidence": evidence, "note": note}

