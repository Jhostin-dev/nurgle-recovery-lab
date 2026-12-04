"""Experimental recovery of a CRC-backed suffix in stored-only DEFLATE."""

from bisect import bisect_right
import struct
from time import monotonic
import zlib

from . import png_file as png

MAX_BYTES = 8 * 1024 * 1024
MAX_RECORDS = 4096
TIME_BUDGET = 2.0
CHANNELS = {0: 1, 2: 3, 6: 4}


def recover(raw: bytes) -> dict:
    """Walk one chain from the zlib header, without searching for signatures."""
    return _recover(raw, huffman=False)


def recover_huffman(raw: bytes) -> dict:
    """Experimental variant: accept a final independent Huffman block."""
    return _recover(raw, huffman=True)


def _recover(raw: bytes, *, huffman: bool) -> dict:
    def reject(reason):
        return {"rejection": reason}

    if not 45 <= len(raw) <= MAX_BYTES:
        return reject("input-size")
    deadline = monotonic() + TIME_BUDGET
    if raw[:16] != png.SIGNATURE + b"\0\0\0\rIHDR":
        return reject("ihdr-framing")
    ihdr = raw[16:29]
    if zlib.crc32(raw[12:29]) != int.from_bytes(raw[29:33], "big"):
        return reject("ihdr-crc")
    if ihdr[9] not in CHANNELS or not png._plausible_ihdr(ihdr):
        return reject("unsupported-geometry")
    width, height = struct.unpack_from(">II", ihdr)
    stride = 1 + width * CHANNELS[ihdr[9]]
    expected = stride * height
    if expected > MAX_BYTES:
        return reject("output-size")

    data = bytearray()
    bad_starts, bad_ends = [], []
    chunks = []
    pos = 33
    view = memoryview(raw)
    for _ in range(MAX_RECORDS):
        if monotonic() >= deadline:
            return reject("time-budget")
        if pos + 12 > len(raw) or raw[pos + 4:pos + 8] != b"IDAT":
            break
        start = pos + 8
        end = start + struct.unpack_from(">I", raw, pos)[0]
        if end + 4 > len(raw):
            return reject("idat-framing")
        logical = len(data)
        data.extend(view[start:end])
        if zlib.crc32(view[pos + 4:end]) != struct.unpack_from(">I", raw, end)[0]:
            if end == start:
                return reject("empty-idat-crc")
            bad_starts.append(logical)
            bad_ends.append(len(data))
        chunks.append((logical, len(data), start))
        pos = end + 4
    if raw[pos:] != png._chunk(b"IEND", b"") or len(data) < 11:
        return reject("unsupported-chunk-layout")
    if not bad_ends:
        return reject("no-damaged-idat")

    def trusted(start, end):
        index = bisect_right(bad_ends, start)
        return index == len(bad_starts) or bad_starts[index] >= end

    cmf, flg = data[:2]
    if not trusted(0, 2) or cmf & 15 != 8 or cmf >> 4 > 7 or flg & 32 or (256 * cmf + flg) % 31:
        return reject("zlib-header")
    if huffman and cmf != 0x78:
        return reject("unsupported-window")

    pos, output_offset = 2, 0
    suffix = bytearray()
    spans = []
    headers = []
    skipped = False
    final_block = None
    for _ in range(MAX_RECORDS):
        if monotonic() >= deadline:
            return reject("time-budget")
        if huffman and pos < len(data) - 4 and data[pos] & 6:
            end = len(data) - 4
            if not skipped or not trusted(pos, len(data)):
                return reject("huffman-boundary-or-crc")
            flags = data[pos] & 7
            if flags not in (3, 5):
                return reject("not-final-huffman")
            remaining = expected - output_offset
            decoder = zlib.decompressobj(-15)
            try:
                decoded = decoder.decompress(memoryview(data)[pos:end], remaining + 1)
            except zlib.error:
                return reject("huffman-decode-or-unknown-history")
            if len(decoded) != remaining or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                return reject("huffman-length-or-end")
            suffix = decoded
            spans = [(pos, end, output_offset)]
            final_block = {"type": "fixed" if flags == 3 else "dynamic",
                           "zlib_range": [pos, end], "initial_history_bytes": 0}
            output_offset += len(decoded)
            pos = end
            break
        if pos + 5 > len(data) - 4 or not trusted(pos, pos + 5):
            return reject("stored-header-unverified")
        flags, size, inverse = struct.unpack_from("<BHH", data, pos)
        if flags & 6 or size ^ inverse != 65535:
            return reject("unsupported-block-or-length")
        headers.append([pos, pos + 5])
        start, end = pos + 5, pos + 5 + size
        if end > len(data) - 4 or output_offset + size > expected:
            return reject("stored-size")
        if size and not trusted(start, end):
            skipped = True
            suffix.clear()
            spans.clear()
        elif skipped and size:
            suffix.extend(memoryview(data)[start:end])
            spans.append((start, end, output_offset))
        output_offset += size
        pos = end
        if flags & 1:
            break
    else:
        return reject("block-budget")
    if huffman and final_block is None:
        return reject("no-final-huffman")
    if pos != len(data) - 4 or output_offset != expected or not trusted(pos, pos + 4):
        return reject("terminal-layout")
    if not suffix:
        return reject("no-intact-suffix")

    suffix_offset = expected - len(suffix)
    start = (-suffix_offset) % stride
    while start < len(suffix) and suffix[start] in (2, 3, 4):
        start += stride
    if start >= len(suffix):
        return reject("missing-filter-history")
    filters = list(suffix[start::stride])
    if filters[0] not in (0, 1) or max(filters) > 4:
        return reject("invalid-filter")
    output_start = suffix_offset + start
    row_start = output_start // stride
    # Map emitted bytes back through the original IDAT payloads. Ignore the
    # discarded predictor-dependent rows and never copy a skipped block.
    ends = [end for _, end, _ in chunks]
    source = []
    for left, end, offset in spans:
        if monotonic() >= deadline:
            return reject("time-budget")
        if final_block is None:
            left += max(0, output_start - offset)
        for index in range(bisect_right(ends, left), len(chunks)):
            chunk_start, chunk_end, physical = chunks[index]
            if chunk_start >= end:
                break
            lower, upper = max(left, chunk_start), min(end, chunk_end)
            if lower < upper:
                source.append([physical + lower - chunk_start, physical + upper - chunk_start])
    cropped = struct.pack(">II", width, height - row_start) + ihdr[8:]
    artifact = (png.SIGNATURE + png._chunk(b"IHDR", cropped)
                + png._chunk(b"IDAT", zlib.compress(memoryview(suffix)[start:], 1))
                + png._chunk(b"IEND", b""))
    if monotonic() >= deadline:
        return reject("time-budget")
    result = {"png": artifact, "file_ranges": source, "decoded_range": [output_start, expected],
            "header_ranges_in_zlib": headers,
            "rows": [row_start, height], "filters": filters,
            "filter_dependency": "first row independent; later rows use only emitted rows",
            "source_adler32_verified": False, "evidence": "original-idat-crc-and-stored-layout"}
    if final_block:
        result["final_block"] = final_block
        result["evidence"] = "original-idat-crc-and-empty-window-inflate"
    return result
