"""Expand the v3/v4 comparison using retained per-candidate evidence."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_stage3_matrix as stage3  # noqa: E402
import run_stage4_matrix as stage4  # noqa: E402
from nurgle_recovery_lab.recovery import pdf_file, zip_file  # noqa: E402

V3 = ROOT / "experiments/runs/stage3-20261203-v3"
REFERENCES = ROOT / "experiments/runs/stage2-seed20261203-v3/references"


def read_trials(path: Path) -> dict[tuple[str, str, str], dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return {(r["reference"], r["profile"], r["trial"]): r for r in csv.DictReader(stream)}


def run(run_id: str) -> Path:
    v4 = ROOT / "experiments/runs" / run_id
    rows = []
    old_trials = read_trials(V3 / "trials.csv")
    with (v4 / "trials.csv").open(encoding="utf-8", newline="") as stream:
        new_rows = list(csv.DictReader(stream))
    for row in new_rows:
        if row["reference_origin"] != "stage2-reference":
            continue
        reference = (REFERENCES / row["reference"]).read_bytes()
        old_case = f"{Path(row['reference']).stem}-{Path(row['reference']).suffix.lstrip('.')}--{row['profile']}--t{row['trial']}"
        old_report_path = V3 / "recovered" / old_case / "recovery_report.json"
        old_report = json.loads(old_report_path.read_text(encoding="utf-8")) if old_report_path.is_file() else {"candidates": []}
        old_candidates = old_report.get("candidates", [])
        old_best = next((c for c in old_candidates if c.get("selected_best")), None)
        old_trial = old_trials[(row["reference"], row["profile"], row["trial"])]
        old_zip = [(c, Path(c["candidate_path"]).read_bytes()) for c in old_candidates
                   if c.get("evidence", {}).get("crc32_valid") and Path(c["candidate_path"]).is_file()]
        expected_zip = stage3._zip_map(reference) if row["format"] == ".zip" else {}
        expected_total = sum(map(len, expected_zip.values()))
        old_exact_zip_bytes = sum(len(expected_zip.get(c.get("evidence", {}).get("entry_name"), b""))
                                  for c, data in old_zip
                                  if expected_zip.get(c.get("evidence", {}).get("entry_name")) == data)
        old_pdf_external = sum(pdf_file.external_validate(Path(c["candidate_path"])).get("valid") is True
                               for c in old_candidates if c.get("extension") == ".pdf" and Path(c["candidate_path"]).is_file())
        old_zip_external = sum(zip_file.external_validate(Path(c["candidate_path"])).get("valid") is True
                               for c in old_candidates if c.get("extension") == ".zip" and Path(c["candidate_path"]).is_file())
        rows.append({
            "reference": row["reference"], "format": row["format"], "size_bytes": row["size_bytes"],
            "profile": row["profile"], "trial": row["trial"], "damage_sha256_same": row["damaged_sha256_matches_v3"],
            "v3_module_open": old_best.get("format_open_success") if old_best else False,
            "v4_module_open": row["module_open_success"],
            "v3_best_readable": old_best.get("readable_content") if old_best else False,
            "v4_best_readable": row["readable_content"],
            "v3_best_structural": old_best.get("format_open_success") if old_best else False,
            "v4_best_structural": row["structural_integrity"],
            "v3_best_fidelity_percent": old_trial["fidelity_percent"],
            "v4_best_fidelity_percent": row["fidelity_percent"],
            "v3_exact_sha256": old_trial["candidate_sha256_matches_reference"],
            "v4_exact_sha256": row["identical_sha256"],
            "v3_verified_zip_entries": len(old_zip), "v4_verified_zip_entries": row["zip_crc_verified_entry_count"],
            "v3_verified_zip_bytes": sum(len(data) for _, data in old_zip), "v4_verified_zip_bytes": row["zip_crc_verified_bytes"],
            "v3_zip_exact_entry_content_percent": 100 * old_exact_zip_bytes / expected_total if expected_total else "",
            "v4_zip_exact_entry_content_percent": row["zip_exact_entry_content_percent"],
            "v3_external_pdf_candidates_valid": old_pdf_external, "v4_external_pdf_candidates_valid": row["external_candidate_valid_count"] if row["format"] == ".pdf" else 0,
            "v3_external_zip_candidates_valid": old_zip_external, "v4_external_zip_candidates_valid": row["external_candidate_valid_count"] if row["format"] == ".zip" else 0,
        })
    path = v4 / "comparison-v3-expanded.csv"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Expanded matched-trial comparison: {len(rows)} cases -> {path}")
    return path


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default="stage4-20261203-v2")
    run(parser.parse_args().run_id)
