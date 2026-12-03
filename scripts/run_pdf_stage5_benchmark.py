"""Paired synthetic probe for recovering PDF text when the ET operator is damaged."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import sys
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nurgle_recovery_lab.recovery import pdf_file  # noqa: E402

DEFAULT_RUN_ID = "stage5-pdf-20261203-v1"
PAYLOAD_SIZES = (12, 24, 40, 64, 80)
REPETITIONS = 4
SEED = 20261203


def _pdf_with_text(payload: str) -> tuple[bytes, bytes]:
    """Return a valid one-page PDF and its uncompressed page content stream."""
    escaped = payload.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("ascii")
    content = b"BT /F1 10 Tf 35 760 Td (" + escaped + b") Tj ET\n"
    stream = b"<< /Length " + str(len(content)).encode("ascii") + b" >>\nstream\n" + content + b"endstream"
    bodies = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        stream,
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n% synthetic ET-operator benchmark\n")
    offsets = [0]
    for number, body in enumerate(bodies, 1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode("ascii") + body + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(output), content


def run(run_id: str = DEFAULT_RUN_ID) -> Path:
    run_root = ROOT / "experiments" / "runs" / run_id
    if run_root.exists():
        raise FileExistsError(f"Refusing to overwrite existing experiment directory: {run_root}")
    references, damaged_dir, recovered_dir = (run_root / name for name in ("references", "damaged", "recovered"))
    for directory in (references, damaged_dir, recovered_dir):
        directory.mkdir(parents=True, exist_ok=False)

    rows = []
    for size in PAYLOAD_SIZES:
        for repetition in range(1, REPETITIONS + 1):
            rng = random.Random(SEED + size * 101 + repetition)
            payload = "".join(rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ") for _ in range(size)).strip()
            reference, content = _pdf_with_text(payload)
            operator = content.rfind(b" ET\n")
            if operator < 0:
                raise AssertionError("synthetic PDF has no terminal ET operator")
            damaged_content = content[:operator] + b" XX\n"
            damaged = reference.replace(content, damaged_content, 1)
            if damaged == reference:
                raise AssertionError("damage operation did not alter the PDF")

            case = f"damaged-et-{size}-r{repetition}"
            reference_path = references / f"{case}.pdf"
            damaged_path = damaged_dir / f"{case}.pdf"
            reference_path.write_bytes(reference)
            damaged_path.write_bytes(damaged)

            # Exact emulation of the previous complete-BT/ET gate: with ET
            # removed, this baseline has no text region to inspect.
            legacy_blocks = list(re.finditer(rb"\bBT\b(.*?)\bET\b", damaged_content, flags=re.S))
            legacy_text_recovered = any(re.search(rb"\)\s*Tj\b", block.group(1)) for block in legacy_blocks)
            tracemalloc.start()
            started = time.perf_counter()
            result = pdf_file.recover(damaged_path)
            elapsed = time.perf_counter() - started
            _current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            text_candidate = next((item for item in result["artifacts"] if item["extension"] == ".txt"), None)
            expected = (payload + "\n").encode("ascii")
            recovered_text = text_candidate["data"] if text_candidate else b""
            rebuilt = next((item for item in result["artifacts"] if item["filename"].endswith("-text-rebuild.pdf")), None)
            rebuilt_path = recovered_dir / f"{case}-rebuilt.pdf"
            external = {"available": False, "valid": None}
            internal_valid = False
            if rebuilt is not None:
                with rebuilt_path.open("xb") as stream:
                    stream.write(rebuilt["data"])
                internal_valid = pdf_file.validate(rebuilt["data"])["valid"]
                external = pdf_file.external_validate(rebuilt_path)
            text_path = recovered_dir / f"{case}.txt"
            if text_candidate:
                with text_path.open("xb") as stream:
                    stream.write(recovered_text)

            rows.append({
                "case": case,
                "payload_size_bytes": len(payload.encode("ascii")),
                "repetition": repetition,
                "reference_sha256": hashlib.sha256(reference).hexdigest(),
                "damaged_sha256": hashlib.sha256(damaged).hexdigest(),
                "v4_emulated_text_recovered": legacy_text_recovered,
                "v5_text_recovered": text_candidate is not None,
                "v5_text_exact": recovered_text == expected,
                "v5_text_fidelity_percent": round(100 * sum(a == b for a, b in zip(recovered_text, expected)) / max(len(expected), 1), 4),
                "rebuilt_pdf_internal_valid": internal_valid,
                "pdfinfo_available": external.get("available", False),
                "rebuilt_pdf_external_open": external.get("valid"),
                "elapsed_seconds": round(elapsed, 6),
                "tracemalloc_peak_bytes": peak,
                "warnings": json.dumps(result["evidence"].get("warnings", []), ensure_ascii=False),
            })

    matrix = run_root / "paired.csv"
    with matrix.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    manifest = {
        "run_id": run_id,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "method": "synthetic one-page PDFs; preserve all bytes except replace the final ET operator with same-length XX",
        "baseline": "previous complete BT..ET region gate emulated with its strict regex",
        "v5": "current bounded parser; salvage only explicit Tj/TJ operands in an unterminated text object",
        "payload_sizes_bytes": list(PAYLOAD_SIZES),
        "repetitions_per_size": REPETITIONS,
        "trial_count": len(rows),
        "max_pdf_bytes": pdf_file.MAX_PDF,
        "max_stream_bytes": pdf_file.MAX_STREAM,
        "max_total_stream_bytes": pdf_file.MAX_TOTAL_STREAMS,
        "external_validator": "Poppler pdfinfo when available; no installation attempted",
    }
    (run_root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"PDF Stage 5 benchmark: {len(rows)} trials -> {matrix}")
    return matrix


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", default=DEFAULT_RUN_ID)
    run(parser.parse_args().run_id)
