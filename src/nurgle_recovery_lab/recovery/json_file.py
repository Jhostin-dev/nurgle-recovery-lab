"""Preserve valid JSON, or salvage complete JSON values without fabricating text."""

from __future__ import annotations

import json
from pathlib import Path

BOUNDARY_CHARS = set(" \t\r\n,:[]{}")


def _flatten(value):
    pending = [value]
    while pending:
        current = pending.pop()
        if isinstance(current, dict):
            for key, child in reversed(list(current.items())):
                pending.append(child)
                pending.append(key)
        elif isinstance(current, list):
            pending.extend(reversed(current))
        else:
            yield current


def recover(path: Path) -> dict:
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
        value = json.loads(text)
        return {"data": data, "source_ranges": [[0, len(data)]], "content_units": list(_flatten(value)), "note": "Valid JSON preserved byte for byte."}
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        text = data.decode("utf-8", errors="surrogateescape")

    # Map decoded character indices back to exact byte offsets, including invalid UTF-8.
    byte_offsets = [0]
    for ch in text:
        byte_offsets.append(byte_offsets[-1] + len(ch.encode("utf-8", errors="surrogateescape")))

    decoder = json.JSONDecoder()
    values = []
    ranges = []
    i = 0
    while i < len(text):
        ch = text[i]
        boundary_before = i == 0 or text[i - 1] in BOUNDARY_CHARS
        if boundary_before and ch in '"[{tfn-0123456789':
            try:
                value, end = decoder.raw_decode(text, i)
                boundary_after = end == len(text) or text[end] in BOUNDARY_CHARS
                has_surrogate = any(0xD800 <= ord(c) <= 0xDFFF for c in text[i:end])
                if boundary_after and not has_surrogate:
                    values.extend(_flatten(value))
                    ranges.append([byte_offsets[i], byte_offsets[end]])
                    i = end
                    continue
            except (json.JSONDecodeError, ValueError, RecursionError):
                pass
        i += 1

    if not values:
        return {"data": b"", "source_ranges": [], "content_units": [], "note": "No complete JSON value could be parsed; no replacement text was invented."}
    rebuilt = (json.dumps(values, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    return {
        "data": rebuilt,
        "source_ranges": ranges,
        "content_units": values,
        "note": "Salvaged complete JSON values into a new JSON array. Array wrapper and delimiters are reconstructed; values are sourced from intact parseable spans.",
    }


def _group_pairs_by_object(
    text: str, pairs: list[tuple[str, str, str, int, int, int, int]]
) -> list[list[tuple[str, str, str, int, int, int, int]]]:
    """Partition verified key/value pairs at object braces or repeated keys."""
    groups: list[list[tuple[str, str, str, int, int, int, int]]] = []
    current: list[tuple[str, str, str, int, int, int, int]] = []
    current_keys: set[str] = set()
    prev_end = 0
    for pair in pairs:
        key, _, _, key_start, _, _, value_end = pair
        gap = text[prev_end:key_start] if current else ""
        if current and (any(ch in "{}" for ch in gap) or key in current_keys):
            groups.append(current)
            current = []
            current_keys = set()
        current.append(pair)
        current_keys.add(key)
        prev_end = value_end
    if current:
        groups.append(current)
    return groups


def recover_object_pairs(path: Path) -> dict:
    """Rebuild conservative JSON object(s) from complete, source-backed pairs."""
    data = path.read_bytes()
    try:
        original = json.loads(data.decode("utf-8"))
        if isinstance(original, dict):
            return {"data": b"", "source_ranges": [], "content_units": [], "note": "Input is already valid JSON; object-pair reconstruction was not needed."}
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        pass
    text = data.decode("utf-8", errors="surrogateescape")
    byte_offsets = [0]
    for ch in text:
        byte_offsets.append(byte_offsets[-1] + len(ch.encode("utf-8", errors="surrogateescape")))
    decoder = json.JSONDecoder()
    pairs: list[tuple[str, str, str, int, int, int, int]] = []
    i = 0
    while i < len(text):
        boundary = i == 0 or text[i - 1] in BOUNDARY_CHARS
        if boundary and text[i] == '"':
            try:
                key, key_end = decoder.raw_decode(text, i)
                if not isinstance(key, str) or any(0xD800 <= ord(ch) <= 0xDFFF for ch in key):
                    i += 1
                    continue
                colon = _skip_json_space(text, key_end)
                if colon >= len(text) or text[colon] != ":":
                    i += 1
                    continue
                value_start = _skip_json_space(text, colon + 1)
                value, value_end = decoder.raw_decode(text, value_start)
                after = _skip_json_space(text, value_end)
                if after < len(text) and text[after] not in ",}]":
                    i += 1
                    continue
                if any(0xD800 <= ord(ch) <= 0xDFFF for ch in text[i:value_end]):
                    i += 1
                    continue
                pairs.append((key, text[i:key_end], text[value_start:value_end], i, key_end, value_start, value_end))
                i = value_end
                continue
            except (json.JSONDecodeError, ValueError, RecursionError):
                pass
        i += 1
    if not pairs:
        return {"data": b"", "source_ranges": [], "content_units": [], "note": "No complete key/value pair was found."}
    groups = _group_pairs_by_object(text, pairs)
    encoded_objects = [
        b"{" + b",".join(key.encode("utf-8") + b":" + value.encode("utf-8") for _, key, value, *_ in group) + b"}"
        for group in groups
    ]
    rebuilt = (encoded_objects[0] if len(encoded_objects) == 1 else b"[" + b",".join(encoded_objects) + b"]") + b"\n"
    try:
        parsed = json.loads(rebuilt.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {"data": b"", "source_ranges": [], "content_units": [], "note": "Source-backed pairs did not form a valid object."}
    ranges = []
    for _, _, _, key_start, key_end, value_start, value_end in pairs:
        ranges.extend(([byte_offsets[key_start], byte_offsets[key_end]], [byte_offsets[value_start], byte_offsets[value_end]]))
    if len(groups) == 1:
        note = f"Rebuilt an object from {len(pairs)} complete source-backed key/value pairs; keys and values are preserved, while outer braces and separators are reconstructed."
    else:
        note = f"Rebuilt {len(groups)} objects in a JSON array from {len(pairs)} complete source-backed key/value pairs; keys and values are preserved within object boundaries, while outer wrappers and separators are reconstructed."
    return {
        "data": rebuilt,
        "source_ranges": ranges,
        "content_units": list(_flatten(parsed)),
        "preserves_associations": True,
        "note": note,
    }


def _skip_json_space(text: str, i: int) -> int:
    while i < len(text) and text[i] in " \t\r\n":
        i += 1
    return i
