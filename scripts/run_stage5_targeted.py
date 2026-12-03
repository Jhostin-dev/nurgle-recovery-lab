"""Reproducible ZIP stored-entry probe for unsigned data descriptors.

All inputs are synthetic. The v4 column emulates its signed-marker-only stored
descriptor path; it does not execute a historical binary or modify old runs.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import struct
import sys
import time
import tracemalloc
import zlib
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nurgle_recovery_lab.recovery import zip_file  # noqa: E402

RUN_ID = "stage5-20261203-zip-unsigned-descriptor-v1"
SIZES = (0, 64, 4096, 65536, 1_048_576)
REPETITIONS = 3
SEED = 20261203


def make_zip(payload: bytes, name: bytes = b"evidence.txt") -> tuple[bytes, bytes]:
    """Return a complete single-entry ZIP and a copy missing CD plus EOCD."""
    crc = zlib.crc32(payload) & 0xFFFFFFFF
    local = zip_file.LOCAL.pack(
        zip_file.LOCAL_SIGNATURE, 20, 0x0008, 0, 0, 0, 0, 0, 0, len(name), 0,
    ) + name + payload + struct.pack("<III", crc, len(payload), len(payload))
    central_offset = len(local)
    central = zip_file.CENTRAL.pack(
        b"PK\x01\x02", 0x0314, 20, 0x0008, 0, 0, 0, crc,
        len(payload), len(payload), len(name), 0, 0, 0, 0, 0, 0,
    ) + name
    eocd = zip_file.EOCD.pack(
        b"PK\x05\x06", 0, 0, 1, 1, len(central), central_offset, 0,
    )
    return local + central + eocd, local


def v4_signed_descriptor_probe(damaged: bytes, body_start: int) -> bytes | None:
    """Emulate the v4 stored-entry branch, which only searched for PK\x07\x08."""
    stop = min(len(damaged), body_start + zip_file.MAX_ENTRY + 16)
    marker = damaged.find(b"PK\x07\x08", body_start, stop)
    while marker >= 0:
        content = damaged[body_start:marker]
        if marker + 16 <= len(damaged):
            _sig, crc, compressed, uncompressed = struct.unpack_from("<4sIII", damaged, marker)
            if compressed == uncompressed == len(content) and zlib.crc32(content) & 0xFFFFFFFF == crc:
                return content
        marker = damaged.find(b"PK\x07\x08", marker + 4, stop)
    return None


def run(run_id: str = RUN_ID) -> Path:
    run_root = ROOT / "experiments" / "runs" / run_id
    if run_root.exists():
        raise FileExistsError(f"Refusing to reuse existing experiment directory: {run_root}")
    refs = run_root / "references"
    damaged_dir = run_root / "damaged"
    recovered_dir = run_root / "recovered"
    for directory in (refs, damaged_dir, recovered_dir):
        directory.mkdir(parents=True, exist_ok=False if directory == refs else True)

    rows = []
    for size in SIZES:
        for repetition in range(1, REPETITIONS + 1):
            rng = random.Random(SEED + size * 17 + repetition)
            payload = bytes(rng.getrandbits(8) for _ in range(size))
            complete, damaged = make_zip(payload)
            case = f"stored-unsigned-{size}-r{repetition}"
            reference_path = refs / f"{case}.zip"
            damaged_path = damaged_dir / f"{case}.zip"
            reference_path.write_bytes(complete)
            damaged_path.write_bytes(damaged)

            with zipfile.ZipFile(reference_path) as archive:
                expected = archive.read("evidence.txt")
            if expected != payload:
                raise AssertionError("synthetic ZIP fixture failed its independent reference read")

            header = zip_file.LOCAL.unpack_from(damaged)
            body_start = zip_file.LOCAL.size + header[-2] + header[-1]
            v4_content = v4_signed_descriptor_probe(damaged, body_start)
            tracemalloc.start()
            started = time.perf_counter()
            result = zip_file.recover(damaged_path)
            elapsed = time.perf_counter() - started
            _current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            recovered = next((a for a in result["artifacts"] if a["data"] == payload), None)
            recovered_exact = recovered is not None
            if recovered is not None:
                output_path = recovered_dir / f"{case}.bin"
                with output_path.open("xb") as stream:
                    stream.write(recovered["data"])
            rows.append({
                "case": case, "payload_size_bytes": size, "repetition": repetition,
                "reference_sha256": hashlib.sha256(complete).hexdigest(),
                "damaged_sha256": hashlib.sha256(damaged).hexdigest(),
                "v4_emulated_entry_recovered": v4_content == payload,
                "v5_entry_recovered": recovered_exact,
                "v5_crc_verified": bool(recovered and recovered["evidence"].get("crc32_valid")),
                "v5_content_fidelity_percent": 100.0 if recovered_exact else 0.0,
                "elapsed_seconds": round(elapsed, 6), "tracemalloc_peak_bytes": peak,
                "diagnostics": json.dumps(result["evidence"].get("warnings", []), ensure_ascii=False),
            })

    csv_path = run_root / "targeted.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    manifest = {
        "run_id": run_id, "generated_utc": datetime.now(timezone.utc).isoformat(),
        "method": "synthetic stored ZIP; complete reference retained; damaged copy omits central directory and EOCD",
        "baseline": "v4 stored-descriptor implementation emulated by its signed PK\\x07\\x08 marker search",
        "v5": "current bounded unsigned-descriptor implementation with size and CRC-32 verification",
        "sizes_bytes": list(SIZES), "repetitions_per_size": REPETITIONS,
        "archive_limit_bytes": zip_file.MAX_ARCHIVE,
        "stored_descriptor_scan_limit_bytes": zip_file.MAX_STORED_DESCRIPTOR_SCAN,
    }
    (run_root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Stage 5 targeted ZIP probe: {len(rows)} trials -> {csv_path}")
    return csv_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default=RUN_ID)
    run(parser.parse_args().run_id)
