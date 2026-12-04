"""Evaluate the unchanged recovery registry on six synthetic formats."""

import argparse
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from nurgle_recovery_lab.recovery.registry import recover_candidates
from nurgle_recovery_lab.simulation import simulate_overwrite
from run_stage4_matrix import _flate_pdf, _multi_idat_png

PROFILES = ("clean", "localized", "low-a", "low-b", "extreme", "erased")
RANDOM_PROFILES = {"low-a": (0.1, 0, 13103), "low-b": (0.1, 0, 13109),
                   "extreme": (0.6, 1, 13121)}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def fixtures():
    """Return one reference and one same-length local damage case per format."""
    png = _multi_idat_png()
    pdf = _flate_pdf("Stage thirteen synthetic document. Reference text survives intact.")
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_STORED) as archive:
        for name, data in (("notes.txt", b"Synthetic archived field notes.\n"),
                           ("data.csv", b"id,value\n1,alpha\n2,beta\n")):
            info = ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            info.create_system = 0
            archive.writestr(info, data)
    zipped = buffer.getvalue()
    txt = "Entrada sintética número 1\r\nReferencia de recuperación\r\nÚltima línea\n".encode()
    csv = 'id,ciudad,nota\n1,Cuenca,"uno, dos"\n2,Loja,completo\n3,Quito,final\n'.encode()
    data_json = '{"records":[{"id":1,"city":"Cuenca"},{"id":2,"city":"Loja"}],"active":true}\n'.encode()
    return {
        "png": (png, 1, b"!", "signature byte"),
        "pdf": (pdf, pdf.rindex(b"startxref"), b"X", "startxref token"),
        "zip": (zipped, zipped.rindex(b"PK\x05\x06"), b"X", "end-of-central-directory signature"),
        "txt": (txt, txt.index(b"sint"), b"\xff", "invalid UTF-8 inside word"),
        "csv": (csv, csv.index(b"Loja"), b"\xff", "invalid UTF-8 in one row"),
        "json": (data_json, data_json.index(b"Loja"), b"\xff", "invalid UTF-8 in one record"),
    }


def damage(reference, profile, localized):
    if profile == "clean":
        return reference, {"method": "none"}
    if profile == "localized":
        offset, replacement, target = localized
        return (reference[:offset] + replacement + reference[offset + len(replacement):],
                {"method": "localized overwrite", "offset": offset, "target": target})
    if profile == "erased":
        return bytes(len(reference)), {"method": "zero fill"}
    density, mode, seed = RANDOM_PROFILES[profile]
    data = simulate_overwrite(reference, density, mode, seed)["data"]
    return data, {"method": "Python simulation", "density": density, "mode": mode, "seed": seed}


def assess(report, reference_hash):
    """Record exactness by output SHA-256; source checksums are separate evidence."""
    candidates = []
    for item in report["candidates"]:
        actual = sha256(Path(item["candidate_path"]).read_bytes())
        if actual != item["sha256"]:
            raise ValueError("Exported artifact does not match its recorded SHA-256")
        candidates.append({
            "strategy": item["strategy"], "extension": item["extension"], "sha256": actual,
            "selected": item["selected_best"], "readable": item["readable_content"],
            "structure_valid": item["format_open_success"], "classification": item["classification"],
            "exact": actual == reference_hash,
        })
    selected = [item for item in candidates if item["selected"]]
    if len(selected) != bool(candidates):
        raise ValueError("Expected one selection when candidates exist")
    return {
        "strategies_run": report["strategies_run"], "candidates": candidates,
        "outcome": ("abstained" if not candidates else "readable_candidate"
                    if any(item["readable"] for item in candidates) else "no_readable_candidate"),
        "any_exact": any(item["exact"] for item in candidates),
        "selected_exact": bool(selected and selected[0]["exact"]),
    }


def run(lab, destination):
    destination = destination.resolve()
    destination.relative_to(lab.resolve() / "work")
    if destination == lab.resolve() / "work":
        raise ValueError("Use a fresh run directory under work")
    destination.mkdir()
    cases = []
    for extension, (reference, *localized) in fixtures().items():
        folder = destination / extension
        folder.mkdir()
        original = folder / f"original.{extension}"
        original.write_bytes(reference)
        reference_hash = sha256(reference)
        for profile in PROFILES:
            damaged, settings = damage(reference, profile, localized)
            source = folder / f"{profile}.{extension}"
            source.write_bytes(damaged)
            report = recover_candidates(source, folder / f"{profile}-recovery", sandbox_root=lab)
            if (report["input_sha256"] != sha256(damaged)
                    or source.read_bytes() != damaged or original.read_bytes() != reference):
                raise ValueError(f"Trial input changed: {extension}/{profile}")
            cases.append({
                "format": extension, "profile": profile, "damage": settings,
                "reference_sha256": reference_hash, "damaged_sha256": report["input_sha256"],
                "modified_bytes": sum(a != b for a, b in zip(reference, damaged, strict=True)),
                **assess(report, reference_hash),
            })
    (destination / "results.json").write_text(json.dumps(cases, indent=2) + "\n", encoding="utf8")
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new directory under the checkout's work folder")
    options = parser.parse_args()
    lab = Path(__file__).resolve().parents[1]
    print(f"{len(run(lab, options.destination))} synthetic trials")
