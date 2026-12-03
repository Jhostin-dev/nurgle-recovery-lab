"""Reproducible synthetic-only matrix; it never launches the upstream corruptor."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import shutil
import struct
import sys
import time
import tracemalloc
import zlib
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nurgle_recovery_lab.analyzer import analyze_file  # noqa: E402
from nurgle_recovery_lab.recovery.engine import recover_file  # noqa: E402
from nurgle_recovery_lab.simulation import simulate_overwrite  # noqa: E402

PROFILES = [
    ("low", 0.10, 0),
    ("extreme", 0.60, 1),
    ("manual-005", 0.05, 0),
    ("manual-025", 0.25, 0),
    ("manual-090", 0.90, 0),
    ("manual-100", 1.00, 0),
]


def _png_chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def _make_png(width: int, height: int) -> bytes:
    raw = b"".join(b"\x00" + bytes((x * 17 + y * 3 + c * 71) % 256 for x in range(width) for c in range(3)) for y in range(height))
    body = b"\x89PNG\r\n\x1a\n"
    body += _png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    body += _png_chunk(b"IDAT", zlib.compress(raw, level=9))
    return body + _png_chunk(b"IEND", b"")


def _make_pdf(lines: int) -> bytes:
    page_lines = [f"BT /F1 10 Tf 30 {760 - (i % 70) * 10} Td (Synthetic line {i:04d}) Tj ET" for i in range(lines)]
    stream = ("\n".join(page_lines) + "\n").encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n%synthetic fixture\n")
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(output)


def _zip_bytes(count: int) -> bytes:
    import io

    output = io.BytesIO()
    with ZipFile(output, "w", compression=ZIP_STORED) as archive:
        for i in range(count):
            info = ZipInfo(f"entry-{i:04d}.txt", date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_STORED
            info.create_system = 0
            archive.writestr(info, f"synthetic entry {i:04d}\n".encode("ascii"))
    return output.getvalue()


def _derived_payloads(originals: dict[str, bytes]) -> dict[str, bytes]:
    text = originals["sample.txt"].decode("utf-8")
    csv_rows = list(csv.reader(originals["sample.csv"].decode("utf-8").splitlines()))
    json_seed = json.loads(originals["sample.json"])
    derived = {
        "derived-text-medium.txt": (text * 24).encode("utf-8"),
        "derived-text-large.txt": (text * 240).encode("utf-8"),
        "derived-csv-medium.csv": ("\n".join([",".join(csv_rows[0])] + [",".join(row) for _ in range(24) for row in csv_rows[1:]]) + "\n").encode("utf-8"),
        "derived-csv-large.csv": ("\n".join([",".join(csv_rows[0])] + [",".join(row) for _ in range(240) for row in csv_rows[1:]]) + "\n").encode("utf-8"),
        "derived-json-medium.json": (json.dumps({"records": [{"id": i, "label": f"item-{i}", "base": json_seed["case"]} for i in range(24)]}, separators=(",", ":")) + "\n").encode("utf-8"),
        "derived-json-large.json": (json.dumps({"records": [{"id": i, "label": f"item-{i}", "base": json_seed["case"]} for i in range(240)]}, separators=(",", ":")) + "\n").encode("utf-8"),
        "derived-png-medium.png": _make_png(32, 32),
        "derived-png-large.png": _make_png(160, 160),
        "derived-pdf-medium.pdf": _make_pdf(32),
        "derived-pdf-large.pdf": _make_pdf(320),
        "derived-zip-medium.zip": _zip_bytes(24),
        "derived-zip-large.zip": _zip_bytes(240),
    }
    return derived


def _validate(path: Path, suffix: str) -> bool | None:
    data = path.read_bytes()
    try:
        if suffix == ".txt":
            value = data.decode("utf-8")
            return bool(value.strip()) and "\x00" not in value
        if suffix == ".csv":
            rows = [row for row in csv.reader(data.decode("utf-8").splitlines(), strict=True) if row]
            return bool(rows) and len({len(row) for row in rows}) == 1
        if suffix == ".json":
            json.loads(data.decode("utf-8"))
            return True
        if suffix == ".png":
            if not data.startswith(b"\x89PNG\r\n\x1a\n"):
                return False
            pos, idat, width, height, ended = 8, bytearray(), None, None, False
            while pos + 12 <= len(data):
                length = struct.unpack(">I", data[pos:pos + 4])[0]
                if pos + 12 + length > len(data):
                    return False
                kind = data[pos + 4:pos + 8]
                body = data[pos + 8:pos + 8 + length]
                crc = struct.unpack(">I", data[pos + 8 + length:pos + 12 + length])[0]
                if zlib.crc32(kind + body) & 0xFFFFFFFF != crc:
                    return False
                if kind == b"IHDR":
                    width, height = struct.unpack(">II", body[:8])
                    if len(body) != 13 or body[8:13] != b"\x08\x02\x00\x00\x00":
                        return False
                elif kind == b"IDAT":
                    idat.extend(body)
                elif kind == b"IEND":
                    ended = length == 0 and pos + 12 == len(data)
                    break
                pos += 12 + length
            if not ended or width is None or height is None:
                return False
            pixels = zlib.decompress(idat)
            return len(pixels) == height * (width * 3 + 1)
        if suffix == ".pdf":
            return data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF") and data.count(b" obj") == data.count(b"endobj")
        if suffix == ".zip":
            if len(data) > 10 * 1024 * 1024:
                return None
            with zipfile.ZipFile(path) as archive:
                infos = archive.infolist()
                if sum(info.file_size for info in infos) > 10 * 1024 * 1024:
                    return None
                return archive.testzip() is None
    except (UnicodeDecodeError, csv.Error, json.JSONDecodeError, OSError, ValueError, struct.error, zlib.error, EOFError, RuntimeError, zipfile.BadZipFile):
        return False
    return None


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run isolated Python-model experiments on synthetic fixtures only.")
    parser.add_argument("--run-id", default=f"stage2-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20261203)
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("--trials must be >= 1")
    run_root = ROOT / "experiments" / "runs" / args.run_id
    if run_root.exists():
        raise SystemExit(f"Refusing to reuse existing run directory: {run_root}")
    refs_dir, damaged_dir, recovered_dir = (run_root / name for name in ("references", "damaged", "recovered"))
    for folder in (refs_dir, damaged_dir, recovered_dir):
        folder.mkdir(parents=True)

    manifest_path = ROOT / "fixtures" / "original" / "SHA256SUMS.json"
    fixture_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    original_payloads = {}
    cases = []
    for name in fixture_manifest:
        path = ROOT / "fixtures" / "original" / name
        payload = path.read_bytes()
        reference = refs_dir / name
        shutil.copyfile(path, reference)
        original_payloads[name] = payload
        cases.append({"name": name, "format": path.suffix.lower(), "reference": reference, "data": payload, "source": "stage1 fixture"})
    for name, payload in _derived_payloads(original_payloads).items():
        reference = refs_dir / name
        reference.write_bytes(payload)
        cases.append({"name": name, "format": reference.suffix.lower(), "reference": reference, "data": payload, "source": "derived synthetic fixture"})

    run_manifest = {
        "run_id": args.run_id,
        "created_at": datetime.now().astimezone().isoformat(),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "seed_base": args.seed,
        "trials_per_case_profile": args.trials,
        "simulation": "Python model; independent uniform position and byte draws, not bit-for-bit C++ std::mt19937/uniform_int_distribution",
        "upstream_executable_used": False,
        "profiles": [{"name": n, "density": d, "mode": m} for n, d, m in PROFILES],
        "reference_files": [{"name": c["name"], "size_bytes": len(c["data"]), "sha256": _sha(c["data"]), "source": c["source"]} for c in cases],
    }
    (run_root / "run_manifest.json").write_text(json.dumps(run_manifest, indent=2) + "\n", encoding="utf-8")

    results = []
    tracemalloc.start()
    for case_idx, case in enumerate(cases):
        for profile_idx, (profile, density, mode) in enumerate(PROFILES):
            for trial in range(args.trials):
                seed = args.seed + case_idx * 10000 + profile_idx * 100 + trial
                sample_id = f"{Path(case['name']).stem}--{profile}--t{trial + 1}{case['format']}"
                damaged = damaged_dir / sample_id
                start = time.perf_counter()
                baseline_memory = tracemalloc.get_traced_memory()[0]
                tracemalloc.reset_peak()
                damaged.write_bytes(case["data"])
                simulated = simulate_overwrite(case["data"], density, mode, seed)
                damaged.write_bytes(simulated["data"])
                damaged_valid = _validate(damaged, case["format"])
                recovery = recover_file(damaged, recovered_dir, case["reference"])
                recovered_valid = None
                output_bytes = None
                if recovery.get("output_path"):
                    output_path = Path(recovery["output_path"])
                    recovered_valid = _validate(output_path, case["format"])
                    output_bytes = output_path.read_bytes()
                elapsed = time.perf_counter() - start
                current, peak = tracemalloc.get_traced_memory()
                ref_sha = _sha(case["data"])
                damaged_sha = _sha(simulated["data"])
                record = {
                    "case": case["name"], "source": case["source"], "format": case["format"],
                    "profile": profile, "density": density, "mode": mode, "trial": trial + 1, "seed": seed,
                    "size_bytes": len(case["data"]), "random_writes": simulated["random_writes"],
                    "unique_selected_positions": simulated["unique_selected_positions"],
                    "effectively_modified_bytes": simulated["effectively_modified_bytes"],
                    "bytes_preserved": simulated["bytes_preserved"],
                    "intact_percent": round(100 * simulated["bytes_preserved"] / len(case["data"]), 4) if case["data"] else 100.0,
                    "damaged_structural_valid": damaged_valid, "recovery_supported": recovery.get("supported", False),
                    "recovery_classification": recovery.get("classification", "MÓDULO NO IMPLEMENTADO"),
                    "recovered_structural_valid": recovered_valid,
                    "reference_content_recovery_percent": recovery.get("reference_content_recovery_percent"),
                    "correct_source_bytes_in_salvaged_spans": recovery.get("correct_source_bytes_in_salvaged_spans"),
                    "correct_source_bytes_percent": round(100 * recovery["correct_source_bytes_in_salvaged_spans"] / len(case["data"]), 4) if recovery.get("correct_source_bytes_in_salvaged_spans") is not None and case["data"] else None,
                    "salvaged_source_span_bytes": recovery.get("salvaged_source_span_bytes"),
                    "damaged_sha256_matches_reference": damaged_sha == ref_sha,
                    "recovered_sha256_matches_reference": recovery.get("sha256_matches_reference"),
                    "elapsed_seconds": round(elapsed, 6),
                "python_tracemalloc_peak_delta_bytes": max(0, peak - baseline_memory),
                    "recovery_note": recovery.get("note"),
                }
                results.append(record)

    (run_root / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = []
    groups = defaultdict(list)
    for row in results:
        groups[(row["format"], row["profile"])].append(row)
    for (fmt, profile), rows in sorted(groups.items()):
        supported = [r for r in rows if r["recovery_supported"]]
        valid_out = [r for r in supported if r["recovered_structural_valid"]]
        contents = [r["reference_content_recovery_percent"] for r in supported if r["reference_content_recovery_percent"] is not None]
        correct_source_pcts = [r["correct_source_bytes_percent"] for r in supported if r["correct_source_bytes_percent"] is not None]
        summary.append({
            "format": fmt, "profile": profile, "trials": len(rows), "supported_trials": len(supported),
            "median_size_bytes": median(r["size_bytes"] for r in rows),
            "median_unique_positions": median(r["unique_selected_positions"] for r in rows),
            "median_bytes_modified": median(r["effectively_modified_bytes"] for r in rows),
            "median_intact_percent": round(median(r["intact_percent"] for r in rows), 4),
            "damaged_structural_valid_percent": round(100 * sum(r["damaged_structural_valid"] is True for r in rows) / len(rows), 2),
            "recovered_structural_valid_percent": round(100 * len(valid_out) / len(supported), 2) if supported else None,
            "median_reference_content_recovery_percent": round(median(contents), 4) if contents else None,
            "median_correct_source_bytes_percent": round(median(correct_source_pcts), 4) if correct_source_pcts else None,
            "recovered_sha256_matches": sum(r["recovered_sha256_matches_reference"] is True for r in supported),
            "complete_count": sum(r["recovery_classification"] == "RECUPERACIÓN COMPLETA" for r in rows),
            "functional_count": sum(r["recovery_classification"] == "RECUPERACIÓN FUNCIONAL" for r in rows),
            "partial_count": sum(r["recovery_classification"] == "RECUPERACIÓN PARCIAL" for r in rows),
            "not_recoverable_count": sum(r["recovery_classification"] == "NO RECUPERABLE" for r in rows),
            "module_missing_count": sum(r["recovery_classification"] == "MÓDULO NO IMPLEMENTADO" for r in rows),
            "median_elapsed_seconds": round(median(r["elapsed_seconds"] for r in rows), 6),
            "median_python_tracemalloc_peak_delta_bytes": int(median(r["python_tracemalloc_peak_delta_bytes"] for r in rows)),
        })
    with (run_root / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)

    report = [
        f"# Etapa 2 — matriz simulada `{args.run_id}`", "",
        f"- Muestras: {len(cases)} ({len(fixture_manifest)} fixtures originales más {len(cases) - len(fixture_manifest)} derivados sintéticos).",
        f"- Ensayos: {len(results)} ({args.trials} repeticiones por muestra y perfil).",
        "- Motor: simulación Python de sorteos uniformes; **no se ejecutó el binario C++ upstream** y la secuencia no es idéntica a `std::mt19937` de C++.",
        "- Cada referencia fue copiada o generada en `references/`; las muestras dañadas y salidas están en subdirectorios separados.",
        "- `reference_content_recovery_percent` usa bytes fuente iguales a referencia para TXT, filas/celdas para CSV y valores hoja para JSON. Es una métrica de laboratorio; sin referencia no se puede calcular.",
        "- Validación PNG: firma, chunks/CRC y descompresión zlib; ZIP: directorio y CRC sobre corpus sintético acotado; PDF: cabecera, EOF y balance de objetos (no parser completo).",
        "- La memoria es pico de asignaciones Python (`tracemalloc`), no RSS del proceso.", "",
        "| Formato | Perfil | Ensayos | Tamaño mediano | Bytes intactos mediana | Válidos dañados | Válidos recuperados | Bytes fuente correctos | Contenido ref. | Clase C/F/P/NR/NI | SHA-256 | Tiempo mediano (s) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary:
        recov = "n/a" if row["recovered_structural_valid_percent"] is None else f"{row['recovered_structural_valid_percent']:.1f}%"
        content = "n/a" if row["median_reference_content_recovery_percent"] is None else f"{row['median_reference_content_recovery_percent']:.1f}%"
        source_bytes = "n/a" if row["median_correct_source_bytes_percent"] is None else f"{row['median_correct_source_bytes_percent']:.1f}%"
        classes = f"{row['complete_count']}/{row['functional_count']}/{row['partial_count']}/{row['not_recoverable_count']}/{row['module_missing_count']}"
        report.append(f"| {row['format'] or 'sin extensión'} | {row['profile']} | {row['trials']} | {row['median_size_bytes']} | {row['median_intact_percent']:.1f}% | {row['damaged_structural_valid_percent']:.1f}% | {recov} | {source_bytes} | {content} | {classes} | {row['recovered_sha256_matches']}/{row['supported_trials']} | {row['median_elapsed_seconds']:.4f} |")
    report.extend(["", "La tabla separa validez estructural de fidelidad semántica y de hash. Una salida válida puede haber perdido contenido; un hash distinto no impide que el documento abra.", ""])
    (run_root / "report.md").write_text("\n".join(report), encoding="utf-8")
    tracemalloc.stop()
    print(f"Synthetic model run complete: {len(results)} trials -> {run_root}")


if __name__ == "__main__":
    main()
