"""Conservative PDF object inspection, bounded Flate decoding and text salvage."""

from __future__ import annotations

import re
import shutil
import subprocess
import zlib
from pathlib import Path

MAX_PDF = 32 * 1024 * 1024
MAX_STREAM = 8 * 1024 * 1024
MAX_TOTAL_STREAMS = 32 * 1024 * 1024
OBJECT_RE = re.compile(rb"(?m)(\d{1,10})\s+(\d{1,5})\s+obj\b")
STREAM_RE = re.compile(rb"\bstream(?:\r\n|\n|\r)")
LENGTH_RE = re.compile(rb"/Length\s+(\d{1,10})(?!\d)(?:\s+(\d{1,5})\s+R\b)?")
INTEGER_OBJECT_RE = re.compile(rb"[\x00\t\n\f\r ]*(\d{1,10})\s+endobj\b")

# Narrow grammar for self-contained plain ASCII text-show records. Requiring
# whole lines keeps arbitrary literals, comments and incomplete operators out.
_NUMBER = rb"[+-]?[0-9]{1,8}(?:\.[0-9]{1,6})?"
_SPACE = rb"[ \t]{1,16}"
_TEXT_LINE = re.compile(
    rb"(?m)^BT" + _SPACE
    + rb"(?:/[A-Za-z0-9_-]{1,64}" + _SPACE + _NUMBER + _SPACE + rb"Tf" + _SPACE + rb")?"
    + rb"(?:" + _NUMBER + _SPACE + _NUMBER + _SPACE + rb"Td" + _SPACE + rb")?"
    + rb"\((?P<literal>[\x20-\x27\x2a-\x5b\x5d-\x7e]{1,512})\)"
    + _SPACE + rb"Tj" + _SPACE + rb"ET[ \t]{0,16}\r?$"
)


def _line_fragments(data: bytes, stem: str) -> dict | None:
    ranges = []
    for match in _TEXT_LINE.finditer(data):
        ranges.append(match.span("literal"))
        if len(ranges) == 2048:
            break
    if not ranges:
        return None
    parts = [data[a:b] for a, b in ranges]
    return {
        "filename": stem + "-literal-fragments.txt", "extension": ".txt",
        "data": b"\n".join(parts), "content_units": [p.decode("ascii") for p in parts],
        "source_ranges": ranges, "source_bytes_verified": 0, "readable": True,
        "structurally_valid": True, "evidence": {"pdf_page_membership": "unverified"},
        "note": "Literal bytes copied from standalone BT/Tj/ET records. Newlines separate fragments. Original text and page membership are unverified.",
    }


def _skip_space(data: bytes, i: int) -> int:
    while i < len(data) and data[i] in b"\x00\t\n\x0c\r ":
        i += 1
    return i


def _literal(data: bytes, i: int) -> tuple[bytes, int] | None:
    if i >= len(data) or data[i] != 40:
        return None
    i += 1
    depth = 1
    out = bytearray()
    while i < len(data) and depth:
        byte = data[i]
        i += 1
        if byte == 92:
            if i >= len(data):
                break
            escaped = data[i]
            i += 1
            simple = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}
            if escaped in simple:
                out.append(simple[escaped])
            elif escaped in (10, 13):
                if escaped == 13 and i < len(data) and data[i] == 10:
                    i += 1
            elif 48 <= escaped <= 55:
                digits = bytearray([escaped])
                for _ in range(2):
                    if i < len(data) and 48 <= data[i] <= 55:
                        digits.append(data[i])
                        i += 1
                    else:
                        break
                out.append(int(digits, 8) & 0xFF)
            else:
                out.append(escaped)
        elif byte == 40:
            depth += 1
            out.append(byte)
        elif byte == 41:
            depth -= 1
            if depth:
                out.append(byte)
        else:
            out.append(byte)
    return (bytes(out), i) if depth == 0 else None


def _hex_string(data: bytes, i: int) -> tuple[bytes, int] | None:
    if i >= len(data) or data[i] != 60 or data[i:i + 2] == b"<<":
        return None
    end = data.find(b">", i + 1)
    if end < 0:
        return None
    raw = re.sub(rb"\s+", b"", data[i + 1:end])
    if not re.fullmatch(rb"[0-9A-Fa-f]*", raw):
        return None
    if len(raw) % 2:
        raw += b"0"
    try:
        return bytes.fromhex(raw.decode("ascii")), end + 1
    except ValueError:
        return None


def _decode_pdf_text(raw: bytes) -> str:
    if raw.startswith(b"\xfe\xff"):
        try:
            return raw[2:].decode("utf-16-be")
        except UnicodeDecodeError:
            return ""
    if raw.startswith(b"\xff\xfe"):
        try:
            return raw[2:].decode("utf-16-le")
        except UnicodeDecodeError:
            return ""
    # PDFDocEncoding and Latin-1 overlap for ASCII; Latin-1 keeps every source byte reversible.
    return raw.decode("latin-1")


def _text_regions(content: bytes, warnings: list[str] | None = None) -> list[tuple[int, int]]:
    """Locate text-object bodies while ignoring strings and comments as operators."""
    regions = []
    active_start = None
    i = 0
    delimiters = b"\x00\t\n\x0c\r ()<>[]{}/%"
    while i < len(content):
        if content[i] in b"\x00\t\n\x0c\r ":
            i += 1
            continue
        if content[i] == 37:  # comment
            newline = content.find(b"\n", i)
            i = len(content) if newline < 0 else newline + 1
            continue
        if content[i] == 40:
            literal = _literal(content, i)
            i = literal[1] if literal else len(content)
            continue
        if content[i] == 60 and content[i:i + 2] != b"<<":
            hex_string = _hex_string(content, i)
            if hex_string:
                i = hex_string[1]
                continue
        if content[i] == 47:  # PDF name; /BT and /ET are not operators.
            i += 1
            while i < len(content) and content[i] not in delimiters:
                i += 1
            continue
        token_start = i
        while i < len(content) and content[i] not in delimiters:
            i += 1
        if token_start == i:
            i += 1
            continue
        token = content[token_start:i]
        if token == b"BT":
            if active_start is not None:
                regions.append((active_start, token_start))
                if warnings is not None:
                    warnings.append("Nested BT operator before ET; salvaged explicit text operands up to the next block")
            active_start = i
        elif token == b"ET" and active_start is not None:
            regions.append((active_start, token_start))
            active_start = None
    if active_start is not None:
        regions.append((active_start, len(content)))
        if warnings is not None:
            warnings.append("Unterminated BT text object; salvaged only explicit Tj/TJ operands before stream end")
    return regions


def _extract_text(content: bytes, warnings: list[str] | None = None) -> list[tuple[str, int, int]]:
    found: list[tuple[str, int, int]] = []
    for region_start, region_end in _text_regions(content, warnings):
        body = content[region_start:region_end]
        i = 0
        while i < len(body):
            if body[i] == 37:  # comment
                newline = body.find(b"\n", i)
                i = len(body) if newline < 0 else newline + 1
                continue
            token = _literal(body, i) or _hex_string(body, i)
            if token is None:
                i += 1
                continue
            raw, end = token
            after = _skip_space(body, end)
            is_tj = body[after:after + 2] == b"Tj"
            open_array = body.rfind(b"[", 0, i) > body.rfind(b"]", 0, i)
            close_array = body.find(b"]", end) if open_array else -1
            array_tj = close_array >= 0 and body[_skip_space(body, close_array + 1):].startswith(b"TJ")
            if (is_tj or array_tj) and raw:
                text = _decode_pdf_text(raw)
                if text and any(ch.isprintable() or ch in "\r\n\t" for ch in text):
                    start_abs = region_start + i
                    end_abs = region_start + end
                    found.append((text, start_abs, end_abs))
            i = end
    return found


def _inflate(stream: bytes) -> bytes | None:
    try:
        decoder = zlib.decompressobj()
        output = decoder.decompress(stream, MAX_STREAM + 1)
        if len(output) > MAX_STREAM or decoder.unconsumed_tail:
            return None
        output += decoder.flush(MAX_STREAM + 1 - len(output))
        if len(output) > MAX_STREAM or not decoder.eof or decoder.unused_data:
            return None
        return output
    except zlib.error:
        return None


def _objects(data: bytes) -> tuple[list[dict], list[str]]:
    objects = []
    warnings = []
    stream_total = 0
    matches = list(OBJECT_RE.finditer(data))
    if len(matches) > 10000:
        return [], ["PDF object count exceeds 10,000 limit"]
    cursor = 0

    def _endobj_before_next_object(search_from: int) -> int:
        end = data.find(b"endobj", search_from)
        following = OBJECT_RE.search(data, search_from)
        return -1 if following is not None and (end < 0 or following.start() < end) else end

    lengths = {}
    for match in matches:
        key = match.group(1), match.group(2)
        integer = INTEGER_OBJECT_RE.match(data, match.end())
        lengths[key] = int(integer.group(1)) if integer and key not in lengths else None

    for index, match in enumerate(matches):
        if match.start() < cursor:
            continue  # A byte sequence inside a length-delimited stream is not a new object.
        number = int(match.group(1))
        record = {"number": number, "generation": int(match.group(2)), "offset": match.start(), "end": match.end(),
                  "stream": False, "decoded_stream": False, "text_items": [], "complete": False,
                  "stream_length_verified": False, "endstream_present": False}
        endobj = _endobj_before_next_object(match.end())
        next_object = matches[index + 1].start() if index + 1 < len(matches) else len(data)
        dictionary_end = min(next_object, match.end() + 65536, endobj if endobj >= 0 else len(data))
        stream_marker = STREAM_RE.search(data, match.end(), dictionary_end)
        stream_start = None
        dictionary = b""
        if stream_marker:
            stream_start = stream_marker.end()
            dictionary = data[match.end():stream_marker.start()]
        stream_end_marker = None
        raw_stream = None
        if stream_start is not None:
            length_match = LENGTH_RE.search(dictionary)
            declared_length = None
            if length_match:
                number_bytes, generation = length_match.groups()
                declared_length = lengths.get((number_bytes, generation)) if generation else int(number_bytes)
            if declared_length is not None:
                end = stream_start + declared_length
                if declared_length <= MAX_STREAM and end <= len(data):
                    cursor_after = end
                    while cursor_after < len(data) and data[cursor_after] in (10, 13):
                        cursor_after += 1
                    if data.startswith(b"endstream", cursor_after):
                        raw_stream = data[stream_start:end]
                        stream_end_marker = cursor_after
                        record["stream_length_verified"] = True
                    elif end <= next_object and not length_match.group(2):
                        raw_stream = data[stream_start:end]
                        warnings.append(f"Object {number} stream ends at its direct /Length without endstream confirmation")
                    record["end"] = end
                else:
                    warnings.append(f"Object {number} /Length exceeds the stream limit or file bounds")
            if raw_stream is None:
                endstream = data.find(b"endstream", stream_start, min(next_object, stream_start + MAX_STREAM + 9))
                if endstream >= 0:
                    raw_stream = data[stream_start:endstream].rstrip(b"\r\n")
                    stream_end_marker = endstream
            if raw_stream is not None:
                record["stream"] = True
                record["endstream_present"] = stream_end_marker is not None
                object_end = _endobj_before_next_object((stream_end_marker + 9) if stream_end_marker is not None else stream_start)
                if object_end >= 0:
                    record["end"] = object_end + 6
                    record["complete"] = True
                    cursor = object_end + 6
                else:
                    record["end"] = (stream_start + len(raw_stream))
                    warnings.append(f"Object {number} stream content recovered without an endobj marker")
                    cursor = record["end"]
                if b"/FlateDecode" in dictionary:
                    stream = _inflate(raw_stream)
                    if stream is None:
                        warnings.append(f"Object {number} Flate stream failed or exceeded its limit")
                        stream = b""
                    else:
                        record["decoded_stream"] = True
                elif b"/Filter" in dictionary:
                    warnings.append(f"Object {number} uses an unsupported stream filter")
                    stream = b""
                else:
                    stream = raw_stream
                    record["decoded_stream"] = True
                stream_total += len(stream)
                if stream_total > MAX_TOTAL_STREAMS:
                    return objects, warnings + ["Total decoded PDF streams exceed 32 MiB limit"]
                record["text_items"] = _extract_text(stream, warnings)
        if not record["stream"]:
            if endobj >= 0:
                record["end"] = endobj + 6
                record["complete"] = True
                cursor = endobj + 6
            else:
                warnings.append(f"Object {number} has no endobj marker")
                cursor = match.end()
        objects.append(record)
    return objects, warnings


def validate(data: bytes) -> dict:
    if len(data) > MAX_PDF:
        return {"valid": False, "notes": ["PDF exceeds 32 MiB limit"]}
    has_header = data.startswith(b"%PDF-")
    has_eof = data.rstrip().endswith(b"%%EOF")
    has_trailer = b"trailer" in data or re.search(rb"/Type\s*/XRef\b", data) is not None
    objects, warnings = _objects(data)
    numbers = [item["number"] for item in objects]
    basic_valid = has_header and has_eof and has_trailer and bool(objects) and len(numbers) == len(set(numbers)) and all(item["complete"] for item in objects)
    notes = list(warnings)
    if not has_header:
        notes.append("PDF header missing")
    if not has_eof:
        notes.append("PDF EOF marker missing")
    if not has_trailer:
        notes.append("PDF trailer or xref-stream marker missing")
    if not objects:
        notes.append("No complete indirect objects found")
    return {"valid": basic_valid, "notes": notes, "object_count": len(objects), "text_strings": sum(len(item["text_items"]) for item in objects)}


def _classic_copy_checks(data: bytes, objects: list[dict], warnings: list[str]) -> bool:
    """Check a bounded subset of classic xref PDFs for copy priority."""
    if warnings or any(o["stream"] and not (o["stream_length_verified"] and o["decoded_stream"])
                       for o in objects):
        return False
    ending = re.search(rb"(?m)^startxref\r?\n([0-9]{1,10})\r?\n%%EOF\s*\Z", data[-256:])
    if ending is None:
        return False
    xref = int(ending[1])
    if xref >= len(data) or len(data) - xref > 512 * 1024:
        return False
    header = re.match(rb"xref\r?\n0 ([0-9]{1,5})\r?\n", data[xref:])
    if header is None or int(header[1]) != len(objects) + 1:
        return False
    position = xref + header.end()
    entry = re.compile(rb"([0-9]{10}) ([0-9]{5}) ([nf]) ?\r?\n")
    free = entry.match(data, position)
    if free is None or free.groups() != (b"0000000000", b"65535", b"f"):
        return False
    position = free.end()
    by_number = {obj["number"]: obj for obj in objects}
    for number in range(1, len(objects) + 1):
        row = entry.match(data, position)
        obj = by_number.get(number)
        if (row is None or obj is None or row[3] != b"n"
                or int(row[1]) != obj["offset"] or int(row[2]) != obj["generation"]
                or obj["end"] > xref):
            return False
        position = row.end()
    trailer = re.match(rb"trailer\s*<<\s*/Size\s+(\d{1,5})\s+/Root\s+(\d{1,10})\s+(\d{1,5})\s+R\s*>>\s*startxref\b",
                       data[position:])
    if trailer is None or int(trailer[1]) != len(objects) + 1:
        return False
    root = by_number.get(int(trailer[2]))
    if root is None or root["generation"] != int(trailer[3]) or root["stream"]:
        return False
    catalog = data[root["offset"]:root["end"]]
    pages = re.search(rb"/Pages\s+(\d{1,10})\s+(\d{1,5})\s+R\b", catalog)
    if pages is None or not re.search(rb"/Type\s*/Catalog\b", catalog):
        return False
    tree = by_number.get(int(pages[1]))
    return bool(tree and tree["generation"] == int(pages[2]) and not tree["stream"]
                and re.search(rb"/Type\s*/Pages\b", data[tree["offset"]:tree["end"]]))


def external_validate(path: Path, *, timeout: float = 5.0) -> dict:
    """Ask Poppler's pdfinfo to parse a candidate, without installing anything."""
    executable = shutil.which("pdfinfo")
    if not executable:
        return {"available": False, "valid": None, "validator": None, "note": "pdfinfo is not installed"}
    try:
        result = subprocess.run([executable, str(path)], capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": True, "valid": False, "validator": "pdfinfo", "note": type(exc).__name__}
    return {"available": True, "valid": result.returncode == 0, "validator": "pdfinfo", "returncode": result.returncode,
            "summary": next((line.strip() for line in result.stdout.splitlines() if line.lower().startswith("pages:")), ""),
            "stderr": result.stderr[:500]}


def _build_pdf(strings: list[str]) -> bytes | None:
    if not strings or any(any(ord(ch) < 32 and ch not in "\t\r\n" or ord(ch) > 126 for ch in s) for s in strings):
        return None
    lines: list[str] = []
    for string in strings:
        # Split long lines without dropping characters; line breaks are layout only.
        if not string:
            lines.append("")
        else:
            lines.extend(string[i:i + 90] for i in range(0, len(string), 90))
    pages = [lines[i:i + 60] for i in range(0, len(lines), 60)] or [[]]
    page_count = len(pages)
    page_ids = list(range(3, 3 + page_count))
    content_ids = list(range(3 + page_count, 3 + 2 * page_count))
    font_id = 3 + 2 * page_count
    objects: list[bytes] = []
    kids = " ".join(f"{number} 0 R" for number in page_ids)
    objects.append(f"<< /Type /Catalog /Pages 2 0 R >>".encode("ascii"))
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {page_count} >>".encode("ascii"))
    for page_id, content_id in zip(page_ids, content_ids):
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R >>".encode("ascii"))
    for page_lines in pages:
        commands = [b"BT /F1 10 Tf 35 760 Td 12 TL"]
        for line in page_lines:
            value = line.encode("ascii").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
            commands.extend((b"(" + value + b") Tj", b"T*"))
        commands.append(b"ET")
        stream = b"\n".join(commands) + b"\n"
        objects.append(b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"endstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    output = bytearray(b"%PDF-1.4\n%synthetic reconstruction\n")
    offsets = [0]
    for i, body in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{i} 0 obj\n".encode("ascii") + body + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(output)


def recover(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) > MAX_PDF:
        return {"artifacts": [], "evidence": {"size_bytes": len(data)}, "note": "PDF exceeds the safe analysis limit."}
    objects, warnings = _objects(data)
    text_items = [item for obj in objects for item in obj["text_items"]]
    extracted = [item[0] for item in text_items]
    strings = [s for s in extracted if s.strip()]
    encoded_text = ("\n".join(strings) + "\n").encode("utf-8") if strings else b""
    structure = validate(data)
    evidence = {"input_validation": structure, "objects": [{k: obj[k] for k in ("number", "generation", "offset", "stream", "decoded_stream", "complete", "stream_length_verified", "endstream_present")} for obj in objects], "warnings": warnings, "extracted_string_count": len(strings), "text_encoding": "ASCII/Latin-1 reversible mapping; PDFDocEncoding may differ outside ASCII"}
    artifacts = []
    if structure["valid"]:
        artifacts.append({
            "filename": path.stem + "-verified-copy.pdf", "extension": ".pdf", "data": data,
            "content_units": extracted, "source_ranges": [[0, len(data)]], "source_bytes_verified": len(data),
            "structurally_valid": True, "readable": bool(strings),
            "evidence": {**evidence, "classic_xref_copy_checks_passed": _classic_copy_checks(data, objects, warnings)},
            "note": "Input passed the bounded PDF checks; source bytes were copied intact. This subset validator is not a full PDF conformance proof.",
        })
    if encoded_text:
        artifacts.append({
            "filename": path.stem + "-extracted.txt", "extension": ".txt", "data": encoded_text,
            "content_units": strings, "source_ranges": [], "source_bytes_verified": sum(len(s.encode("latin-1", "replace")) for s in strings),
            "structurally_valid": True, "readable": True, "evidence": evidence,
            "note": "Extracted text strings from complete text-showing operators in decoded content streams; output text is not represented as a complete original PDF.",
        })
        rebuilt = _build_pdf(strings)
        if rebuilt is not None:
            rebuilt_validation = validate(rebuilt)
            if rebuilt_validation["valid"]:
                artifacts.append({
                    "filename": path.stem + "-text-rebuild.pdf", "extension": ".pdf", "data": rebuilt,
                    "content_units": strings, "source_ranges": [], "source_bytes_verified": sum(len(s) for s in strings),
                    "structurally_valid": True, "readable": True,
                    "evidence": {**evidence, "rebuild_validation": rebuilt_validation, "reconstructed_layout": True},
                    "note": "New minimal PDF rebuilt from extracted ASCII strings. Page layout/font/objects are reconstructed, not recovered from the input.",
                })
    if structure["valid"] and not artifacts:
        artifacts.append({
            "filename": path.stem + "-verified-copy.pdf", "extension": ".pdf", "data": data,
            "content_units": [], "source_ranges": [[0, len(data)]], "source_bytes_verified": len(data),
            "structurally_valid": True, "readable": False, "evidence": evidence,
            "note": "Input passed bounded PDF structure checks and was copied without modification; no text-showing strings were recovered.",
        })
    if not structure["valid"]:
        fragment = _line_fragments(data, path.stem)
        if fragment:
            artifacts.append(fragment)
    return {"artifacts": artifacts, "evidence": evidence, "note": f"Inspected {len(objects)} PDF objects and extracted {len(strings)} stream text strings."}
