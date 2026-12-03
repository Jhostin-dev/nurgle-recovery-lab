"""Read-only first-pass binary analyzer; observations are not proof of damage."""

from __future__ import annotations

import hashlib
import json
import math
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "PNG"),
    (b"%PDF-", "PDF"),
    (b"PK\x03\x04", "ZIP"),
    (b"\xff\xd8\xff", "JPEG"),
    (b"GIF87a", "GIF"),
    (b"GIF89a", "GIF"),
    (b"\x7fELF", "ELF"),
)


def _signature(data: bytes) -> str | None:
    for magic, kind in SIGNATURES:
        if data.startswith(magic):
            return kind
    return None


def _entropy(counts: Counter[int], size: int) -> float:
    if not size:
        return 0.0
    return -sum((n / size) * math.log2(n / size) for n in counts.values())


def _structure(path: Path, kind: str | None, head: bytes, tail: bytes) -> list[str]:
    notes: list[str] = []
    if kind == "PNG":
        if len(head) < 8:
            notes.append("PNG header is truncated")
        if b"IEND\xaeB`\x82" not in tail:
            notes.append("PNG IEND marker not found near end")
    elif kind == "PDF" and b"%%EOF" not in tail:
        notes.append("PDF EOF marker not found near end")
    elif kind == "ZIP":
        try:
            with zipfile.ZipFile(path, "r") as archive:
                archive.infolist()  # Parse directory metadata; do not decompress members.
        except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
            notes.append(f"ZIP container check failed: {type(exc).__name__}")
    elif kind is None and path.suffix.lower() in {".json", ".txt", ".csv"}:
        try:
            if path.stat().st_size > 4 * 1024 * 1024:
                notes.append("Text/JSON syntax check skipped: file exceeds 4 MiB limit")
                return notes
            data = path.read_bytes()
            text = data.decode("utf-8")
            if path.suffix.lower() == ".json":
                json.loads(text)
        except (UnicodeDecodeError, json.JSONDecodeError, OSError):
            notes.append("Text/JSON decoding or syntax check failed")
    return notes


def analyze_file(path: str | Path, chunk_size: int = 1024 * 1024) -> dict[str, Any]:
    """Inspect a regular file without changing it and return reproducible facts.

    The analyzer streams the file to compute size, SHA-256, byte histogram and
    entropy. Format observations are heuristic and do not assert recoverability.
    """
    file_path = Path(path)
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not file_path.is_file():
        raise FileNotFoundError(file_path)

    digest = hashlib.sha256()
    counts: Counter[int] = Counter()
    head = bytearray()
    tail = b""
    size = 0
    with file_path.open("rb") as stream:
        while block := stream.read(chunk_size):
            size += len(block)
            digest.update(block)
            counts.update(block)
            if len(head) < 64:
                head.extend(block[: 64 - len(head)])
            tail = (tail + block)[-4096:]

    magic_type = _signature(bytes(head))
    extension = file_path.suffix.lower().lstrip(".") or None
    probable_type = magic_type or ({"txt": "TEXT", "csv": "CSV", "json": "JSON"}.get(extension))
    notes = _structure(file_path, magic_type, bytes(head), tail)
    printable = sum(n for byte, n in counts.items() if byte in (9, 10, 13) or 32 <= byte <= 126)
    return {
        "path": str(file_path),
        "size_bytes": size,
        "sha256": digest.hexdigest(),
        "extension_hint": extension,
        "detected_type": magic_type,
        "probable_type": probable_type,
        "header_hex": bytes(head[:32]).hex(" "),
        "entropy_bits_per_byte": round(_entropy(counts, size), 6),
        "unique_byte_values": len(counts),
        "printable_ascii_fraction": round(printable / size, 6) if size else 0.0,
        "structural_observations": notes,
        "assessment": "observations only; damage and exact recovery require reference-based validation",
    }
