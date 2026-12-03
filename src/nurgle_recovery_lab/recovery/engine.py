"""Dispatch format recovery and write results to new files only."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from . import csv_file, json_file, text_file

HANDLERS = {".txt": text_file.recover, ".csv": csv_file.recover, ".json": json_file.recover}


def _validation(suffix: str, data: bytes) -> bool:
    try:
        if suffix == ".json":
            json.loads(data.decode("utf-8"))
            return True
        if suffix == ".csv":
            rows = list(csv.reader(data.decode("utf-8").splitlines(), strict=True))
            nonempty = [r for r in rows if r]
            return bool(nonempty) and len({len(r) for r in nonempty}) <= 1
        if suffix == ".txt":
            text = data.decode("utf-8")
            return bool(text.strip()) and "\x00" not in text
    except (UnicodeDecodeError, json.JSONDecodeError, csv.Error):
        return False
    return False


def _content_score(suffix: str, reference: bytes, damaged: bytes, units: list, ranges: list[list[int]]) -> tuple[float, int, int, bool]:
    """Lab-only reference scoring; content units are never used to create output."""
    if suffix == ".txt":
        # Salvage is offset-preserving for text. Count only retained source bytes
        # that match the hidden lab reference; do not guess alignment.
        matches = sum(1 for start, end in ranges for i in range(start, min(end, len(damaged), len(reference))) if damaged[i] == reference[i])
        return (100.0 * matches / len(reference) if reference else 0.0, matches, len(reference), bool(reference) and matches == len(reference))

    if suffix == ".csv":
        try:
            expected_rows = [row for row in csv.reader(reference.decode("utf-8").splitlines()) if row]
        except (UnicodeDecodeError, csv.Error):
            return 0.0, 0, 0, False
        expected = Counter(tuple(row) for row in expected_rows)
        found = Counter(tuple(row) for row in units if isinstance(row, list))
        matched = sum(min(count, found[row]) * len(row) for row, count in expected.items())
        total = sum(len(row) * count for row, count in expected.items())
        return (100.0 * matched / total if total else 0.0, matched, total, total > 0 and expected == found)

    if suffix == ".json":
        try:
            original = json.loads(reference.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return 0.0, 0, 0, False
        expected_units = list(json_file._flatten(original))
        expected = Counter((type(value).__name__, json.dumps(value, ensure_ascii=False, sort_keys=True)) for value in expected_units)
        found = Counter((type(value).__name__, json.dumps(value, ensure_ascii=False, sort_keys=True)) for value in units)
        matched = sum(min(count, found[key]) for key, count in expected.items())
        total = sum(expected.values())
        return (100.0 * matched / total if total else 0.0, matched, total, total > 0 and expected == found)
    return 0.0, 0, 0, False


def recover_file(input_path: str | Path, output_dir: str | Path, reference_path: str | Path | None = None) -> dict:
    """Recover a supported file to a new path, refusing to overwrite any output."""
    source = Path(input_path)
    if not source.is_file():
        raise FileNotFoundError(source)
    output_root = Path(output_dir)
    output_root.mkdir(parents=True, exist_ok=True)
    handler = HANDLERS.get(source.suffix.lower())
    if handler is None:
        return {"input_path": str(source), "format": source.suffix.lower() or "unknown", "supported": False, "output_path": None, "note": "No recovery module is implemented for this format yet."}

    recovered = handler(source)
    output_bytes: bytes = recovered["data"]
    target = output_root / source.name
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite recovery output: {target}")
    target.write_bytes(output_bytes)

    spans = recovered["source_ranges"]
    damaged = source.read_bytes()
    ref_bytes = Path(reference_path).read_bytes() if reference_path is not None else None
    exact_source = sum(end - start for start, end in spans)
    correct_source = None
    content_percent = content_matched = content_total = None
    content_complete = None
    if ref_bytes is not None:
        correct_source = sum(1 for start, end in spans for i in range(start, min(end, len(damaged), len(ref_bytes))) if damaged[i] == ref_bytes[i])
        content_percent, content_matched, content_total, content_complete = _content_score(source.suffix.lower(), ref_bytes, damaged, recovered["content_units"], spans)
    valid = _validation(source.suffix.lower(), output_bytes)
    useful = bool(recovered["content_units"])
    if ref_bytes is not None and valid and content_complete:
        classification = "RECUPERACIÓN COMPLETA"
    elif valid and useful:
        classification = "RECUPERACIÓN FUNCIONAL"
    elif useful:
        classification = "RECUPERACIÓN PARCIAL"
    else:
        classification = "NO RECUPERABLE"
    reference_hash = hashlib.sha256(ref_bytes).hexdigest() if ref_bytes is not None else None
    output_hash = hashlib.sha256(output_bytes).hexdigest()
    return {
        "input_path": str(source),
        "output_path": str(target),
        "format": source.suffix.lower(),
        "supported": True,
        "classification": classification,
        "structurally_valid": valid,
        "sha256_matches_reference": output_hash == reference_hash if reference_hash is not None else None,
        "output_sha256": output_hash,
        "correct_source_bytes_in_salvaged_spans": correct_source,
        "salvaged_source_span_bytes": exact_source,
        "reference_content_units_matched": content_matched,
        "reference_content_units_total": content_total,
        "reference_content_complete": content_complete,
        "reference_content_recovery_percent": round(content_percent, 4) if content_percent is not None else None,
        "source_ranges": spans,
        "note": recovered["note"],
    }
