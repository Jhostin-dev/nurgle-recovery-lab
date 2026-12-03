"""Stage 4 synthetic matrix with v3-matched seeds and independent validators."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import struct
import sys
import time
import tracemalloc
import zipfile
import zlib
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import run_stage3_matrix as base  # noqa: E402
from nurgle_recovery_lab.recovery import pdf_file, png_file, zip_file  # noqa: E402
from nurgle_recovery_lab.recovery.registry import _validate_output, recover_candidates  # noqa: E402
from nurgle_recovery_lab.simulation import simulate_overwrite  # noqa: E402

V3_ROOT = ROOT / "experiments/runs/stage3-20261203-v3"
STAGE2_REFS = ROOT / "experiments/runs/stage2-seed20261203-v3/references"
PROFILES = base.PROFILES


def _png_chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def _multi_idat_png(width: int = 96, height: int = 64) -> bytes:
    rows = []
    for y in range(height):
        row = bytes((x * 19 + y * 11 + c * 67) & 255 for x in range(width) for c in range(3))
        rows.append(b"\x00" + row)
    encoded = zlib.compress(b"".join(rows), 9)
    cuts = [len(encoded) * i // 4 for i in range(5)]
    pieces = [encoded[cuts[i]:cuts[i + 1]] for i in range(4)]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return png_file.SIGNATURE + _png_chunk(b"IHDR", ihdr) + b"".join(_png_chunk(b"IDAT", part) for part in pieces) + _png_chunk(b"IEND", b"")


def _flate_pdf(text: str) -> bytes:
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("ascii")
    stream = zlib.compress(b"BT /F1 12 Tf 35 760 Td (" + escaped + b") Tj ET\n")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" /Filter /FlateDecode >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n% stage4 synthetic flate fixture\n")
    offsets = [0]
    for number, body in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode("ascii") + body + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(output)


def _descriptor_zip() -> bytes:
    class NonSeekable(io.BytesIO):
        def seekable(self):
            return False
        def seek(self, *_args, **_kwargs):
            raise io.UnsupportedOperation

    output = NonSeekable()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("safe/descriptor-a.txt", b"A CRC-verified streamed entry with useful text.\n")
        archive.writestr("safe/descriptor-b.txt", b"A second independent ZIP member.\n")
    return output.getvalue()


def _semantic(candidate: bytes, extension: str, evidence: dict) -> bool:
    try:
        if evidence.get("recovery_source") and not evidence.get("crc32_valid"):
            return False
        if extension == ".txt":
            text = candidate.decode("utf-8")
            words = [word for word in text.split() if any(ch.isalpha() for ch in word)]
            return len(text.strip()) >= 12 and len(words) >= 2 and "\x00" not in text
        if extension == ".csv":
            rows = [row for row in __import__("csv").reader(io.StringIO(candidate.decode("utf-8"), newline="")) if row]
            return len(rows) >= 2 and len(rows[0]) >= 2 and len({len(row) for row in rows}) == 1 and any(cell.strip() for row in rows[1:] for cell in row)
        if extension == ".json":
            value = json.loads(candidate.decode("utf-8"))
            scalars = [v for v in base._flatten(value) if v is not None and (not isinstance(v, str) or any(ch.isalnum() for ch in v))]
            return len(scalars) >= 2
        if extension == ".png":
            result = png_file.validate(candidate)
            return bool(result.get("valid") and result.get("decoded_rows", 0) > 0 and result.get("pixel_bytes", 0) >= 3)
        if extension == ".pdf":
            result = pdf_file.validate(candidate)
            texts = [t for obj in pdf_file._objects(candidate)[0] for t, *_ in obj["text_items"]]
            words = [word for text in texts for word in text.split() if any(ch.isalpha() for ch in word)]
            return bool(result.get("valid") and len(words) >= 3)
        if extension == ".zip":
            result = zip_file.external_validate(Path(evidence.get("candidate_path", ""))) if evidence.get("candidate_path") else {"valid": False}
            return bool(result.get("valid") and evidence.get("all_entry_crcs_valid") and evidence.get("entry_count", 0) > 0)
        if evidence.get("crc32_valid") and candidate:
            try:
                text = candidate.decode("utf-8")
                return len([w for w in text.split() if any(ch.isalpha() for ch in w)]) >= 2
            except UnicodeDecodeError:
                return len(candidate) >= 16
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError, csv.Error):
        return False
    return False


def _external_open(candidate_path: Path, extension: str) -> dict:
    if extension == ".pdf":
        return pdf_file.external_validate(candidate_path)
    if extension == ".zip":
        return zip_file.external_validate(candidate_path)
    return {"available": False, "valid": None, "validator": None}


def _diagnostic(path: Path, ext: str) -> str:
    module = {".png": png_file, ".pdf": pdf_file, ".zip": zip_file}.get(ext)
    if module is None:
        return ""
    try:
        result = module.recover(path)
        evidence = result.get("evidence", {})
        warnings = evidence.get("warnings", [])
        if ext == ".pdf":
            warnings += evidence.get("input_validation", {}).get("notes", [])
        return json.dumps({"note": result.get("note"), "warnings": warnings[:12]}, ensure_ascii=False)
    except (OSError, ValueError, RuntimeError, RecursionError) as exc:
        return json.dumps({"exception": type(exc).__name__})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default="stage4-20261203-v1")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--seed-run-id", default=None, help="Reuse another run id for deterministic paired trials")
    parser.add_argument("--reuse-new-references-from", default=None, help="Reuse generated reference bytes from a prior run")
    args = parser.parse_args()
    if args.trials < 1 or args.trials > 10 or not args.run_id.replace("-", "").replace("_", "").isalnum():
        parser.error("run-id must be simple and trials must be from 1 to 10")
    run_root = ROOT / "experiments" / "runs" / args.run_id
    if run_root.exists():
        parser.error(f"refusing to overwrite existing run: {run_root}")
    refs_out = run_root / "references"
    damaged_root = run_root / "damaged"
    recovered_root = run_root / "recovered"
    refs_out.mkdir(parents=True)
    damaged_root.mkdir()
    recovered_root.mkdir()
    new_payloads = {
        "stage4-png-multi-idat.png": _multi_idat_png(),
        "stage4-pdf-flate.pdf": _flate_pdf("Stage four flate stream retains searchable synthetic text."),
        "stage4-zip-descriptor.zip": _descriptor_zip(),
    }
    if args.reuse_new_references_from:
        paired_refs = ROOT / "experiments" / "runs" / args.reuse_new_references_from / "references"
        if not paired_refs.is_dir():
            parser.error("reuse-new-references-from must name a run with a references directory")
        for name in new_payloads:
            prior_reference = paired_refs / name
            if prior_reference.is_file():
                new_payloads[name] = prior_reference.read_bytes()
    for name, payload in new_payloads.items():
        (refs_out / name).write_bytes(payload)
    existing = sorted(path for path in STAGE2_REFS.iterdir() if path.suffix.lower() in {".txt", ".csv", ".json", ".png", ".pdf", ".zip"})
    new_refs = sorted(refs_out.iterdir())
    references = existing + new_refs
    baseline_rows = list(csv.DictReader((V3_ROOT / "trials.csv").open(encoding="utf-8", newline="")))
    baseline = {(r["reference"], r["profile"], int(r["trial"])): r for r in baseline_rows}
    rows = []
    tracemalloc.start()
    for ref in references:
        original = ref.read_bytes()
        is_old = ref.parent == STAGE2_REFS
        for profile, density, mode in PROFILES:
            for trial in range(1, args.trials + 1):
                seed_run = "stage3-20261203-v3" if is_old else (args.seed_run_id or args.run_id)
                seed = int.from_bytes(hashlib.sha256(f"{seed_run}|{ref.name}|{profile}|{trial}".encode()).digest()[:8], "big")
                model = simulate_overwrite(original, density, mode, seed)
                case_id = f"{ref.stem}-{ref.suffix.lstrip('.')}--{profile}--t{trial}"
                damaged = damaged_root / f"{case_id}{ref.suffix.lower()}"
                damaged.write_bytes(model["data"])
                output_dir = recovered_root / case_id
                tracemalloc.reset_peak()
                started = time.perf_counter()
                try:
                    report = recover_candidates(damaged, output_dir, sandbox_root=ROOT)
                except (OSError, ValueError, RuntimeError, RecursionError) as exc:
                    report = {"candidates": [], "error": type(exc).__name__}
                selected = next((item for item in report.get("candidates", []) if item.get("selected_best")), None)
                candidate_path = Path(selected["candidate_path"]) if selected else None
                candidate = candidate_path.read_bytes() if candidate_path and candidate_path.is_file() else b""
                extension = selected["extension"] if selected else ""
                module_open, readable, structure = base._opening(candidate, extension) if selected else (False, False, False)
                evidence = dict(selected.get("evidence", {})) if selected else {}
                evidence["candidate_path"] = str(candidate_path) if candidate_path else ""
                external = _external_open(candidate_path, extension) if candidate_path else {"available": False, "valid": None, "validator": None}
                opening = external["valid"] if external.get("available") and external.get("valid") is not None else module_open
                candidate_checks = []
                for item in report.get("candidates", []):
                    item_path = Path(item["candidate_path"])
                    item_bytes = item_path.read_bytes() if item_path.is_file() else b""
                    item_evidence = dict(item.get("evidence", {}))
                    item_evidence["candidate_path"] = str(item_path)
                    readable_value = _validate_output(item["extension"], item_bytes, None)[1] if item_bytes else False
                    item_external = _external_open(item_path, item["extension"]) if item_path.is_file() else {"available": False, "valid": None, "validator": None}
                    candidate_checks.append((item, item_bytes, readable_value, _semantic(item_bytes, item["extension"], item_evidence), item_external))
                useful = any(check[3] for check in candidate_checks)
                fidelity = base._fidelity(original, candidate, ref.suffix.lower(), extension, evidence) if selected else None
                diagnostic = _diagnostic(damaged, ref.suffix.lower())
                elapsed = time.perf_counter() - started
                _current, peak = tracemalloc.get_traced_memory()
                prior = baseline.get((ref.name, profile, trial)) if is_old else None
                prior_hash = prior["damaged_copy_sha256"] if prior else None
                zip_expected = base._zip_map(original) if ref.suffix.lower() == ".zip" else {}
                zip_total = sum(map(len, zip_expected.values()))
                zip_verified = [(item, item_bytes) for item, item_bytes, _readable, _useful, _external in candidate_checks
                                if item.get("evidence", {}).get("crc32_valid")]
                external_candidates = [check[4] for check in candidate_checks if check[4].get("available")]
                zip_exact_bytes = sum(len(zip_expected.get(item.get("evidence", {}).get("entry_name"), b""))
                                      for item, item_bytes in zip_verified
                                      if zip_expected.get(item.get("evidence", {}).get("entry_name")) == item_bytes)
                rows.append({
                    "reference": ref.name, "reference_origin": "stage2-reference" if is_old else "new-stage4-synthetic",
                    "format": ref.suffix.lower(), "size_bytes": len(original), "profile": profile, "density": density,
                    "trial": trial, "seed": seed, "damage_matches_v3_seed": prior is not None,
                    "damaged_copy_sha256": hashlib.sha256(model["data"]).hexdigest(),
                    "damaged_sha256_matches_v3": hashlib.sha256(model["data"]).hexdigest() == prior_hash if prior_hash else None,
                    "unique_selected_positions": model["unique_selected_positions"], "bytes_modified": model["effectively_modified_bytes"],
                    "intact_percent": 100 * model["bytes_preserved"] / len(original) if original else 100.0,
                    "candidate_extension": extension, "selected_strategy": selected.get("strategy") if selected else None,
                    "candidate_count": len(report.get("candidates", [])),
                    "external_candidate_valid_count": sum(result.get("valid") is True for result in external_candidates),
                    "external_candidate_count": len(external_candidates),
                    "opening_success": opening, "module_open_success": module_open, "external_validator": external.get("validator"),
                    "external_validator_available": external.get("available"), "external_open_success": external.get("valid"),
                    "readable_content": readable, "any_candidate_readable": any(c[2] for c in candidate_checks),
                    "semantically_useful": useful, "structural_integrity": structure,
                    "fidelity_percent": round(fidelity, 4) if fidelity is not None else None,
                    "zip_crc_verified_entry_count": len(zip_verified), "zip_crc_verified_bytes": sum(len(b) for _, b in zip_verified),
                    "zip_exact_entry_content_percent": round(100 * zip_exact_bytes / zip_total, 4) if zip_total else None,
                    "identical_sha256": hashlib.sha256(candidate).digest() == hashlib.sha256(original).digest() if candidate else False,
                    "classification": selected.get("classification") if selected else "NO RECUPERABLE",
                    "diagnostic": diagnostic, "error": report.get("error"), "elapsed_seconds": round(elapsed, 6),
                    "python_tracemalloc_peak_bytes": peak,
                })
    tracemalloc.stop()
    with (run_root / "trials.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summaries = []
    for ref in references:
        for profile, *_rest in PROFILES:
            group = [r for r in rows if r["reference"] == ref.name and r["profile"] == profile]
            if not group:
                continue
            item = {"reference": ref.name, "format": ref.suffix.lower(), "size_bytes": len(ref.read_bytes()), "profile": profile, "trials": len(group)}
            for field in ("opening_success", "readable_content", "semantically_useful", "structural_integrity", "identical_sha256"):
                item[field + "_percent"] = round(100 * sum(r[field] is True for r in group) / len(group), 2)
            fidelities = [r["fidelity_percent"] for r in group if r["fidelity_percent"] is not None]
            item["median_fidelity_percent"] = round(median(fidelities), 4) if fidelities else None
            item["median_intact_percent"] = round(median(r["intact_percent"] for r in group), 4)
            item["median_elapsed_seconds"] = round(median(r["elapsed_seconds"] for r in group), 6)
            item["median_python_tracemalloc_peak_bytes"] = int(median(r["python_tracemalloc_peak_bytes"] for r in group))
            item["external_validator_available"] = any(r["external_validator_available"] is True for r in group)
            item["median_candidate_count"] = round(median(r["candidate_count"] for r in group), 2)
            item["median_external_candidate_valid_count"] = median(r["external_candidate_valid_count"] for r in group)
            item["median_zip_crc_verified_entry_count"] = median(r["zip_crc_verified_entry_count"] for r in group)
            item["median_zip_crc_verified_bytes"] = median(r["zip_crc_verified_bytes"] for r in group)
            zip_fidelity = [r["zip_exact_entry_content_percent"] for r in group if r["zip_exact_entry_content_percent"] is not None]
            item["median_zip_exact_entry_content_percent"] = round(median(zip_fidelity), 4) if zip_fidelity else None
            summaries.append(item)
    with (run_root / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summaries[0]))
        writer.writeheader()
        writer.writerows(summaries)

    comparisons = []
    for row in rows:
        if row["reference_origin"] != "stage2-reference":
            continue
        prior = baseline[(row["reference"], row["profile"], row["trial"])]
        baseline_case = f"{Path(row['reference']).stem}-{Path(row['reference']).suffix.lstrip('.')}--{row['profile']}--t{row['trial']}"
        baseline_report_path = V3_ROOT / "recovered" / baseline_case / "recovery_report.json"
        baseline_external = {"available": False, "valid": None, "validator": None}
        if baseline_report_path.is_file():
            baseline_report = json.loads(baseline_report_path.read_text(encoding="utf-8"))
            baseline_best = next((c for c in baseline_report.get("candidates", []) if c.get("selected_best")), None)
            if baseline_best:
                old_ext = baseline_best.get("extension")
                old_path = Path(baseline_best["candidate_path"])
                if old_ext in {".pdf", ".zip"} and old_path.is_file():
                    baseline_external = _external_open(old_path, old_ext)
        comparisons.append({
            "reference": row["reference"], "format": row["format"], "size_bytes": row["size_bytes"],
            "profile": row["profile"], "trial": row["trial"], "damage_sha256_same_as_v3": row["damaged_sha256_matches_v3"],
            "v3_module_open_success": prior["opening_success"], "v4_module_open_success": row["module_open_success"],
            "v3_external_validator": baseline_external.get("validator"), "v3_external_open_success": baseline_external.get("valid"),
            "v4_external_validator": row["external_validator"], "v4_external_open_success": row["external_open_success"],
            "v3_readable": prior["readable_content"], "v4_readable": row["readable_content"],
            "v3_structural": prior["structural_integrity"], "v4_structural": row["structural_integrity"],
            "v3_fidelity_percent": prior["fidelity_percent"], "v4_fidelity_percent": row["fidelity_percent"],
            "v3_identical_sha256": prior["candidate_sha256_matches_reference"], "v4_identical_sha256": row["identical_sha256"],
        })
    with (run_root / "comparison-v3.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(comparisons[0]))
        writer.writeheader()
        writer.writerows(comparisons)
    diagnostic_counts = Counter()
    for row in rows:
        if row["format"] not in {".png", ".pdf", ".zip"}:
            continue
        try:
            diag = json.loads(row["diagnostic"] or "{}")
        except json.JSONDecodeError:
            diag = {}
        clues = diag.get("warnings", [])
        root_cause = next((x for x in clues if any(token in x.lower() for token in ("crc", "zlib", "scanline", "ihdr", "central", "local", "endobj", "flate", "xref", "eof"))), diag.get("note", "no specific warning"))
        diagnostic_counts[(row["format"], str(root_cause)[:110])] += 1
    diag_rows = [{"format": fmt, "diagnostic": clue, "count": count} for (fmt, clue), count in diagnostic_counts.most_common()]
    with (run_root / "failure-diagnostics.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["format", "diagnostic", "count"])
        writer.writeheader()
        writer.writerows(diag_rows)
    manifest = {"run_id": args.run_id, "generated_utc": datetime.now(timezone.utc).isoformat(), "trial_count": len(rows),
                "same_seed_policy": "Existing references use the v3 seed derivation; new fixtures use new_fixture_seed_run_id.",
                "new_fixture_seed_run_id": args.seed_run_id or args.run_id,
                "reused_new_references_from": args.reuse_new_references_from,
                "reference_source": "experiments/runs/stage2-seed20261203-v3/references",
                "new_reference_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in new_payloads.items()},
                "external_validators": {"pdf": "Poppler pdfinfo when installed", "zip": "Windows tar/libarchive when installed", "png": "no independent PNG validator found"}}
    (run_root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Stage 4 synthetic matrix complete: {len(rows)} trials; report directory: {run_root}")


if __name__ == "__main__":
    main()

