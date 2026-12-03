"""Synthetic-only recovery matrix for stage 3. Never invokes the C++ corruptor."""

from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import json
import os
import sys
import time
import tracemalloc
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nurgle_recovery_lab.recovery import json_file, pdf_file, png_file
from nurgle_recovery_lab.recovery.registry import _validate_output, recover_candidates
from nurgle_recovery_lab.simulation import simulate_overwrite

REFERENCE_ROOT = ROOT / "experiments/runs/stage2-seed20261203-v3/references"
PROFILES = [("low", .10, 0), ("extreme", .60, 1), ("manual-005", .05, 0), ("manual-025", .25, 0), ("manual-090", .90, 0), ("manual-100", 1.0, 0)]
TARGET_FORMATS = {".txt", ".csv", ".json", ".png", ".pdf", ".zip"}


def _flatten(value):
    return list(json_file._flatten(value))


def _csv_cells(data: bytes) -> Counter:
    import io
    import csv as csv_module
    return Counter(cell for row in csv_module.reader(io.StringIO(data.decode("utf-8"), newline="")) for cell in row)


def _pixel_digest(data: bytes) -> str | None:
    check = png_file.validate(data)
    if not check.get("valid"):
        return None
    chunks, _, _ = png_file._parse_chunks(data)
    import struct
    ihdr = chunks[0].data
    width, height, depth, color, *_ = struct.unpack(">IIBBBBB", ihdr)
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    import zlib
    raw = zlib.decompress(b"".join(c.data for c in chunks if c.kind == b"IDAT"))
    rows, notes = png_file._unfilter(raw, width, height, channels)
    return hashlib.sha256(b"".join(rows)).hexdigest() if len(rows) == height and not notes else None


def _pdf_text(data: bytes) -> bytes:
    temp = ROOT / "work" / f"stage3-pdf-ref-{hashlib.sha256(data).hexdigest()[:16]}.pdf"
    temp.parent.mkdir(parents=True, exist_ok=True)
    if not temp.exists():
        temp.write_bytes(data)
    result = pdf_file.recover(temp)
    temp.unlink(missing_ok=True)
    text_item = next((item["data"] for item in result["artifacts"] if item["extension"] == ".txt"), b"")
    return text_item


def _zip_map(data: bytes) -> dict[str, bytes]:
    import io
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if len(archive.infolist()) > 5000 or sum(x.file_size for x in archive.infolist()) > 64 * 1024 * 1024:
                return {}
            result = {}
            for info in archive.infolist():
                if info.is_dir() or info.file_size > 16 * 1024 * 1024:
                    continue
                try:
                    result[info.filename] = archive.read(info)
                except (zipfile.BadZipFile, RuntimeError, OSError):
                    continue
            return result
    except (zipfile.BadZipFile, OSError):
        return {}


def _fidelity(original: bytes, candidate: bytes, ext: str, candidate_ext: str, evidence: dict) -> float | None:
    try:
        if ext == ".txt" and candidate_ext == ".txt":
            a, b = original.decode("utf-8"), candidate.decode("utf-8")
            return 100 * difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
        if ext == ".csv" and candidate_ext == ".csv":
            expected, found = _csv_cells(original), _csv_cells(candidate)
            total = sum(expected.values())
            return 100 * sum(min(n, found[key]) for key, n in expected.items()) / total if total else None
        if ext == ".json" and candidate_ext == ".json":
            expected, found = Counter(map(repr, _flatten(json.loads(original)))), Counter(map(repr, _flatten(json.loads(candidate))))
            total = sum(expected.values())
            return 100 * sum(min(n, found[key]) for key, n in expected.items()) / total if total else None
        if ext == ".png" and candidate_ext == ".png":
            return 100.0 if _pixel_digest(original) == _pixel_digest(candidate) and _pixel_digest(candidate) else 0.0
        if ext == ".pdf":
            source_text = _pdf_text(original).decode("utf-8", errors="replace")
            output_text = _pdf_text(candidate).decode("utf-8", errors="replace") if candidate_ext == ".pdf" else candidate.decode("utf-8", errors="replace")
            return 100 * difflib.SequenceMatcher(None, source_text, output_text, autojunk=False).ratio() if source_text else None
        if ext == ".zip":
            expected = _zip_map(original)
            if candidate_ext == ".zip":
                found = _zip_map(candidate)
            else:
                name = evidence.get("entry_name")
                found = {name: candidate} if name else {}
            total = sum(map(len, expected.values()))
            good = sum(len(content) for name, content in expected.items() if found.get(name) == content)
            return 100 * good / total if total else None
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError):
        return None
    return None


def _opening(candidate: bytes, ext: str) -> tuple[bool | None, bool, bool]:
    structurally_valid, readable, _score, _content = _validate_output(ext, candidate, None)
    return structurally_valid, readable, structurally_valid is True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default="stage3-20261203-v1")
    parser.add_argument("--trials", type=int, default=3)
    args = parser.parse_args()
    if args.trials < 1 or args.trials > 10 or not args.run_id.replace("-", "").replace("_", "").isalnum():
        parser.error("run-id must be simple and trials must be from 1 to 10")
    run_root = ROOT / "experiments" / "runs" / args.run_id
    if run_root.exists():
        parser.error(f"refusing to overwrite existing run: {run_root}")
    damaged_root = run_root / "damaged"
    recovered_root = run_root / "recovered"
    damaged_root.mkdir(parents=True)
    recovered_root.mkdir()
    references = sorted(p for p in REFERENCE_ROOT.iterdir() if p.suffix.lower() in TARGET_FORMATS)
    rows = []
    tracemalloc.start()
    for ref in references:
        original = ref.read_bytes()
        for profile, density, mode in PROFILES:
            for trial in range(1, args.trials + 1):
                seed = int.from_bytes(hashlib.sha256(f"{args.run_id}|{ref.name}|{profile}|{trial}".encode()).digest()[:8], "big")
                model = simulate_overwrite(original, density, mode, seed)
                # Include the suffix: multiple references (sample.csv/json/etc.) share a stem.
                case_id = f"{ref.stem}-{ref.suffix.lstrip('.')}--{profile}--t{trial}"
                damaged = damaged_root / f"{case_id}{ref.suffix.lower()}"
                damaged.write_bytes(model["data"])
                outdir = recovered_root / case_id
                tracemalloc.reset_peak()
                started = time.perf_counter()
                try:
                    report = recover_candidates(damaged, outdir, sandbox_root=ROOT)
                except (OSError, ValueError, RuntimeError, RecursionError) as exc:
                    report = {"best_candidate": None, "candidates": [], "error": type(exc).__name__}
                elapsed = time.perf_counter() - started
                current, peak = tracemalloc.get_traced_memory()
                selected = next((x for x in report.get("candidates", []) if x.get("selected_best")), None)
                best_path = Path(selected["candidate_path"]) if selected else None
                candidate = best_path.read_bytes() if best_path and best_path.is_file() else b""
                cand_ext = selected["extension"] if selected else ""
                opening, readable, structural = _opening(candidate, cand_ext) if selected else (False, False, False)
                fidelity = _fidelity(original, candidate, ref.suffix.lower(), cand_ext, selected.get("evidence", {}) if selected else {}) if selected else None
                rows.append({
                    "reference": ref.name, "format": ref.suffix.lower(), "size_bytes": len(original), "profile": profile,
                    "density": density, "trial": trial, "seed": seed,
                    "unique_selected_positions": model["unique_selected_positions"], "bytes_modified": model["effectively_modified_bytes"],
                    "intact_percent": 100 * model["bytes_preserved"] / len(original) if original else 100.0,
                    "damaged_copy_sha256": hashlib.sha256(model["data"]).hexdigest(),
                    "candidate_extension": cand_ext, "opening_success": opening, "readable_content": readable,
                    "fidelity_percent": round(fidelity, 4) if fidelity is not None else None,
                    "structural_integrity": structural,
                    "candidate_sha256_matches_reference": bool(candidate) and hashlib.sha256(candidate).digest() == hashlib.sha256(original).digest(),
                    "elapsed_seconds": round(elapsed, 6), "python_tracemalloc_peak_bytes": peak,
                    "classification": selected.get("classification") if selected else "NO RECUPERABLE",
                    "selected_strategy": selected.get("strategy") if selected else None,
                    "error": report.get("error"),
                })
    tracemalloc.stop()
    fields = list(rows[0]) if rows else []
    with (run_root / "trials.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    summaries = []
    for ref in references:
        for profile, _, _ in PROFILES:
            group = [r for r in rows if r["reference"] == ref.name and r["profile"] == profile]
            if not group:
                continue
            def pct(field):
                return round(100 * sum(r[field] is True for r in group) / len(group), 2)
            fidelity_values = [r["fidelity_percent"] for r in group if r["fidelity_percent"] is not None]
            summaries.append({
                "reference": ref.name, "format": ref.suffix.lower(), "size_bytes": len(ref.read_bytes()), "profile": profile,
                "trials": len(group), "opening_success_percent": pct("opening_success"),
                "readable_content_percent": pct("readable_content"),
                "median_fidelity_percent": round(median(fidelity_values), 4) if fidelity_values else None,
                "structural_integrity_percent": pct("structural_integrity"),
                "median_intact_percent": round(median(r["intact_percent"] for r in group), 4),
                "median_bytes_modified": median(r["bytes_modified"] for r in group),
                "median_time_seconds": round(median(r["elapsed_seconds"] for r in group), 6),
                "median_python_tracemalloc_peak_bytes": int(median(r["python_tracemalloc_peak_bytes"] for r in group)),
                "sha256_matches": sum(r["candidate_sha256_matches_reference"] for r in group),
            })
    with (run_root / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summaries[0]))
        writer.writeheader()
        writer.writerows(summaries)
    lines = [
        f"# Matriz experimental Etapa 3 — `{args.run_id}`", "",
        f"- Referencias sintéticas: {len(references)}; ensayos: {len(rows)} ({args.trials} por referencia y perfil).",
        "- El daño es una simulación controlada en Python de sorteos uniformes; el corruptor C++ upstream no se ejecutó ni compiló en este entorno.",
        "- Las métricas se mantienen separadas: apertura/validación, legibilidad, fidelidad de contenido y estructura. La fidelidad depende del formato (TXT/PDF: similitud de secuencia; CSV: celdas exactas; JSON: valores hoja; PNG: píxeles exactos; ZIP: contenido de entradas exacto). No son directamente intercambiables entre formatos.",
        "- El pico de memoria es `tracemalloc` de Python, no RSS. La similitud TXT/PDF es una medida aproximada y no demuestra bytes originales exactos.",
        "- Las referencias y pruebas anteriores no se modificaron. Cada muestra dañada y cada candidato se guardaron en subdirectorios independientes.", "",
        "| Referencia | Formato | Bytes | Perfil | Abrir % | Legible % | Fidelidad mediana % | Estructura % | Intactos mediana % | Modificados | Tiempo mediano s | Pico Python bytes | SHA iguales |",
        "|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in summaries:
        fidelity = "n/a" if r["median_fidelity_percent"] is None else f"{r['median_fidelity_percent']:.2f}%"
        lines.append(f"| {r['reference']} | {r['format']} | {r['size_bytes']} | {r['profile']} | {r['opening_success_percent']:.1f}% | {r['readable_content_percent']:.1f}% | {fidelity} | {r['structural_integrity_percent']:.1f}% | {r['median_intact_percent']:.2f}% | {r['median_bytes_modified']} | {r['median_time_seconds']:.5f} | {r['median_python_tracemalloc_peak_bytes']} | {r['sha256_matches']}/{r['trials']} |")
    lines.extend(["", "Las reconstrucciones con contenido reordenado/reformateado pueden ser legibles con hash distinto. El contenido inferido no se produce como sustituto de fragmentos desconocidos. ZIP puede recuperar entradas aunque el archivo contenedor no sobreviva.", ""])
    (run_root / "report.md").write_text("\n".join(lines), encoding="utf-8")
    manifest = {"run_id": args.run_id, "generated_utc": datetime.now(timezone.utc).isoformat(), "engine": "Python simulation + recovery registry", "references": [p.name for p in references], "profiles": PROFILES, "trials": len(rows)}
    (run_root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Stage 3 synthetic-only matrix complete: {len(rows)} trials; report: {run_root / 'report.md'}")


if __name__ == "__main__":
    main()
