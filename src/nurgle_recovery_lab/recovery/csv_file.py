"""Salvage structurally valid CSV rows and record their original byte spans."""

from __future__ import annotations

import csv
import io
import re
from collections import Counter
from pathlib import Path


def _parse_row(line: str) -> list[str] | None:
    if "\x00" in line:
        return None
    try:
        rows = list(csv.reader([line], strict=True))
        return rows[0] if len(rows) == 1 else None
    except (csv.Error, UnicodeError):
        return None


def recover(path: Path) -> dict:
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
        if "\x00" in text:
            raise csv.Error("NUL in CSV input")
        lines = list(csv.reader(io.StringIO(text, newline=""), strict=True))
        widths = {len(row) for row in lines if row}
        if len(widths) <= 1:
            return {"data": data, "source_ranges": [[0, len(data)]], "content_units": [row for row in lines if row], "note": "Valid UTF-8 CSV preserved byte for byte."}
    except (csv.Error, UnicodeDecodeError):
        pass

    accepted: list[tuple[int, int, list[str]]] = []
    start = 0
    for line in data.splitlines(keepends=True):
        end = start + len(line)
        try:
            decoded = line.decode("utf-8").rstrip("\r\n")
            row = _parse_row(decoded)
        except UnicodeDecodeError:
            row = None
        if row:
            accepted.append((start, end, row))
        start = end
    if start < len(data):
        try:
            row = _parse_row(data[start:].decode("utf-8"))
            if row:
                accepted.append((start, len(data), row))
        except UnicodeDecodeError:
            pass

    if not accepted:
        # In the unquoted dialect a comma terminates a field unambiguously.
        # Keep a rectangular projection of leading fields in source order.
        if len(data) <= 1024 * 1024 and b'"' not in data:
            prefixes = []
            pattern = rb"(?m)^(?:[A-Za-z0-9 ._-]{1,128},){2,64}"
            for match in re.finditer(pattern, data):
                prefix = match[0][:-1]
                prefixes.append((match.start(), prefix.split(b",")))
                if len(prefixes) == 2048:
                    break
            if prefixes:
                width = min(len(fields) for _, fields in prefixes)
                rows = [b",".join(fields[:width]) for _, fields in prefixes]
                return {
                    "data": b"\n".join(rows),
                    "source_ranges": [[start, start + len(row)] for (start, _), row in zip(prefixes, rows)],
                    "content_units": [row.decode("ascii").split(",") for row in rows],
                    "note": "Partial CSV: copied leading comma-terminated fields. Remaining columns omitted. Row separators reconstructed; original field values unverified.",
                }
        return {"data": b"", "source_ranges": [], "content_units": [], "note": "No complete, parseable CSV row found."}
    counts = Counter(len(row) for _, _, row in accepted)
    expected_width = counts.most_common(1)[0][0]
    selected = [(a, b, row) for a, b, row in accepted if len(row) == expected_width]
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerows(row for _, _, row in selected)
    return {
        "data": output.getvalue().encode("utf-8"),
        "source_ranges": [[a, b] for a, b, _ in selected],
        "content_units": [row for _, _, row in selected],
        "note": f"Salvaged {len(selected)} parseable rows with the predominant width ({expected_width} columns); row order retained.",
    }
