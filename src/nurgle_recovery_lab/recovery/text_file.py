"""Recover legible UTF-8/ASCII text without inventing missing characters."""

from __future__ import annotations

from pathlib import Path


def recover(path: Path) -> dict:
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
        if "\x00" not in text and all(ch.isprintable() or ch in "\r\n\t" for ch in text):
            return {"data": data, "source_ranges": [[0, len(data)]], "content_units": [text] if text else [], "note": "Valid UTF-8 preserved byte for byte."}
    except UnicodeDecodeError:
        pass

    text = data.decode("utf-8", errors="surrogateescape")
    runs: list[tuple[int, int, str]] = []
    byte_offset = 0
    run_start: int | None = None
    run_chars: list[str] = []
    for ch in text:
        encoded = ch.encode("utf-8", errors="surrogateescape")
        end = byte_offset + len(encoded)
        usable = ch not in "\x00" and (ch in "\r\n\t" or (not 0xDC80 <= ord(ch) <= 0xDCFF and ch.isprintable()))
        if usable:
            if run_start is None:
                run_start = byte_offset
            run_chars.append(ch)
        else:
            if run_start is not None:
                runs.append((run_start, byte_offset, "".join(run_chars)))
            run_start, run_chars = None, []
        byte_offset = end
    if run_start is not None:
        runs.append((run_start, byte_offset, "".join(run_chars)))

    runs = [run for run in runs if run[1] > run[0]]
    parts = []
    for _, _, fragment in runs:
        if parts and not parts[-1].endswith(("\r", "\n")) and not fragment.startswith(("\r", "\n")):
            parts.append("\n")
        parts.append(fragment)
    recovered_text = "".join(parts)
    return {
        "data": recovered_text.encode("utf-8"),
        "source_ranges": [[start, end] for start, end, _ in runs],
        "content_units": [recovered_text] if recovered_text else [],
        "note": "Extracted printable UTF-8 runs; inserted line breaks separate fragments and are not original bytes.",
    }
