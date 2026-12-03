"""Deterministic format-structure probes, separate from the random damage matrix."""

from __future__ import annotations

import csv
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from nurgle_recovery_lab.recovery import pdf_file, png_file, zip_file  # noqa: E402
from nurgle_recovery_lab.recovery.registry import _validate_output, recover_candidates  # noqa: E402
import run_stage4_matrix as fixtures  # noqa: E402
import run_stage3_matrix as base  # noqa: E402


def _target_cases(refs: Path) -> list[tuple[str, str, bytes, str]]:
    png = (refs / "stage4-png-multi-idat.png").read_bytes()
    ihdr = bytearray(png)
    struct.pack_into(">I", ihdr, 8, 0x7FFFFFFF)
    idat_crc = bytearray(png)
    idat_pos = png.index(b"IDAT") - 4
    idat_len = struct.unpack_from(">I", idat_crc, idat_pos)[0]
    idat_crc[idat_pos + 8 + idat_len] ^= 1
    idat_length = bytearray(png)
    struct.pack_into(">I", idat_length, idat_pos, 0x7FFFFFFF)

    pdf = (refs / "stage4-pdf-flate.pdf").read_bytes()
    stream_object = pdf.find(b"4 0 obj")
    endobj_pos = pdf.find(b"endobj", stream_object)
    pdf_endobj = pdf[:endobj_pos] + b"xxxxxx" + pdf[endobj_pos + 6:]
    xref_pos = pdf.find(b"xref\n")
    pdf_xref = pdf[:xref_pos] + b"xxxxx" + pdf[xref_pos + 5:]

    zip_data = (refs / "stage4-zip-descriptor.zip").read_bytes()
    local_signature = bytearray(zip_data)
    local_signature[0] ^= 1
    central_pos = zip_data.find(b"PK\x01\x02")
    zip_local_only = zip_data[:central_pos]
    central_damage = bytearray(zip_data)
    central_damage[central_pos] ^= 1
    return [
        ("png-ihdr-length", ".png", bytes(ihdr), "IHDR length field overwritten; IHDR CRC and 13-byte payload retained"),
        ("png-idat-crc", ".png", bytes(idat_crc), "Only first IDAT CRC field overwritten; compressed stream retained"),
        ("png-idat-length", ".png", bytes(idat_length), "First IDAT length overwritten; data, stored CRC, next IDAT CRC retained"),
        ("pdf-endobj", ".pdf", pdf_endobj, "Content stream /Length and Flate bytes retained; its endobj marker overwritten"),
        ("pdf-xref", ".pdf", pdf_xref, "xref table marker overwritten; indirect objects and extracted text retained"),
        ("zip-local-signature", ".zip", bytes(local_signature), "First local signature damaged; central sizes, name, method, CRC and payload retained"),
        ("zip-central-record", ".zip", bytes(central_damage), "First central-directory signature damaged; local descriptor entries retained"),
        ("zip-central-removed", ".zip", zip_local_only, "Central directory removed; local entries retain explicit data descriptors and CRCs"),
    ]


def _best_semantic(candidate: bytes, extension: str, evidence: dict) -> bool:
    try:
        if extension == ".txt":
            text = candidate.decode("utf-8")
            return len(text.strip()) >= 12 and len([w for w in text.split() if any(c.isalpha() for c in w)]) >= 2
        if extension == ".png":
            check = png_file.validate(candidate)
            return bool(check.get("valid") and check.get("decoded_rows", 0))
        if extension == ".pdf":
            items = [t for obj in pdf_file._objects(candidate)[0] for t, *_ in obj["text_items"]]
            return sum(any(c.isalpha() for c in w) for t in items for w in t.split()) >= 3
        if extension == ".zip":
            external = zip_file.external_validate(Path(evidence.get("candidate_path", ""))) if evidence.get("candidate_path") else {"valid": False}
            return bool(external.get("valid") and evidence.get("all_entry_crcs_valid") and evidence.get("entry_count", 0))
        if extension == ".zip":
            return bool(evidence.get("all_entry_crcs_valid") and evidence.get("entry_count"))
        if evidence.get("crc32_valid"):
            text = candidate.decode("utf-8")
            return len([w for w in text.split() if any(c.isalpha() for c in w)]) >= 2
    except (UnicodeDecodeError, ValueError, RecursionError):
        return False
    return False


def run(run_id: str) -> Path:
    root = ROOT / "experiments" / "runs" / run_id
    if not (root / "references").is_dir():
        raise FileNotFoundError(f"Stage 4 references not found: {root / 'references'}")
    target_root = root / "targeted"
    damaged_root = target_root / "damaged"
    recovered_root = target_root / "recovered"
    if target_root.exists():
        raise FileExistsError(f"Refusing to overwrite targeted probes: {target_root}")
    damaged_root.mkdir(parents=True)
    recovered_root.mkdir()
    cases = _target_cases(root / "references")
    rows = []
    for name, extension, damaged_data, rationale in cases:
        original_name = "stage4-png-multi-idat.png" if name.startswith("png-") else "stage4-pdf-flate.pdf" if name.startswith("pdf-") else "stage4-zip-descriptor.zip"
        original = (root / "references" / original_name).read_bytes()
        damaged_path = damaged_root / f"{name}{extension}"
        damaged_path.write_bytes(damaged_data)
        output_dir = recovered_root / name
        report = recover_candidates(damaged_path, output_dir, sandbox_root=ROOT)
        selected = next((c for c in report["candidates"] if c.get("selected_best")), None)
        output = Path(selected["candidate_path"]) if selected else None
        candidate = output.read_bytes() if output and output.is_file() else b""
        candidate_ext = selected["extension"] if selected else ""
        evidence = selected.get("evidence", {}) if selected else {}
        if selected:
            valid, readable, _score, _units = _validate_output(candidate_ext, candidate, None)
            module_open, structural = valid, valid is True
        else:
            module_open, readable, structural = False, False, False
        external = pdf_file.external_validate(output) if output and candidate_ext == ".pdf" else zip_file.external_validate(output) if output and candidate_ext == ".zip" else {"available": False, "valid": None, "validator": None}
        open_success = external["valid"] if external.get("available") else module_open
        fidelity = base._fidelity(original, candidate, extension, candidate_ext, evidence) if selected else None
        items = [c for c in report["candidates"] if c.get("container_integrity_verified") or c.get("evidence", {}).get("crc32_valid")]
        expected_zip = base._zip_map(original) if extension == ".zip" else {}
        zip_bytes = sum(map(len, expected_zip.values()))
        zip_good = sum(len(expected_zip.get(c.get("evidence", {}).get("entry_name"), b""))
                       for c in items
                       if expected_zip.get(c.get("evidence", {}).get("entry_name")) == Path(c["candidate_path"]).read_bytes())
        external_pdf_candidates = [pdf_file.external_validate(Path(c["candidate_path"])) for c in report["candidates"]
                                   if c.get("extension") == ".pdf"]
        module = {".png": png_file, ".pdf": pdf_file, ".zip": zip_file}[extension]
        diagnostic = module.recover(damaged_path)
        diag_evidence = diagnostic.get("evidence", {})
        rows.append({
            "case": name, "format": extension, "damage_description": rationale,
            "input_sha256": hashlib.sha256(damaged_data).hexdigest(), "original_sha256": hashlib.sha256(original).hexdigest(),
            "candidate_count": len(report["candidates"]), "selected_strategy": selected.get("strategy") if selected else None,
            "candidate_extension": candidate_ext, "opening_success": open_success, "module_open_success": module_open,
            "external_validator": external.get("validator"), "external_valid": external.get("valid"),
            "readable_content": readable,
            "semantically_useful": any(_best_semantic(Path(c["candidate_path"]).read_bytes(), c["extension"],
                                                       {**c.get("evidence", {}), "candidate_path": c["candidate_path"]}) for c in report["candidates"]),
            "structural_integrity": structural, "fidelity_percent": round(fidelity, 4) if fidelity is not None else None,
            "identical_sha256": bool(candidate) and hashlib.sha256(candidate).digest() == hashlib.sha256(original).digest(),
            "crc_verified_outputs": len(items), "crc_verified_entry_bytes": sum(Path(c["candidate_path"]).stat().st_size for c in items),
            "zip_exact_entry_content_percent": round(100 * zip_good / zip_bytes, 4) if zip_bytes else None,
            "external_pdf_candidate_valid_count": sum(x.get("valid") is True for x in external_pdf_candidates),
            "diagnostic": json.dumps({"note": diagnostic.get("note"), "evidence": diag_evidence}, ensure_ascii=False)[:4000],
        })
    with (target_root / "targeted.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Targeted synthetic probes complete: {len(rows)} cases -> {target_root}")
    return target_root


if __name__ == "__main__":
    parser = __import__("argparse").ArgumentParser()
    parser.add_argument("--run-id", default="stage4-20261203-v1")
    run(parser.parse_args().run_id)
