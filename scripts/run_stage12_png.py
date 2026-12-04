"""Replay stage 11 inputs against the Huffman prototype and the registry."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import tracemalloc
from unittest.mock import patch

from nurgle_recovery_lab.recovery import png_stored_suffix, registry

STRATEGY = "png-huffman-suffix"
ARCHIVE = Path(__file__).resolve().parents[1] / "reports/stage11-png-huffman-results.json"


def measure(operation):
    tracemalloc.start()
    start = time.perf_counter()
    try:
        result = operation()
        return result, {"seconds": time.perf_counter() - start, "peak_bytes": tracemalloc.get_traced_memory()[1]}
    finally:
        tracemalloc.stop()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replay(lab, previous, out):
    out.relative_to(lab / "experiments/runs")
    out.mkdir()
    archive = {row["case"]: row for row in json.loads(ARCHIVE.read_text(encoding="utf8"))}
    trials = json.loads((previous / "trials.json").read_text(encoding="utf8"))
    if len(trials) != len(archive) or {t["case"] for t in trials} != archive.keys():
        raise ValueError("Stage 11 trial set differs from archive")
    records = []
    for trial in trials:
        case = trial["case"]
        historical = trial["group"] == "historical"
        old = archive[case]
        if historical:
            damaged = lab / "experiments/runs/stage7-general-v1/damaged" / f"{case}.png"
        else:
            damaged = previous / f"{case}-damaged.png"
        original = Path(trial["original"]).resolve()
        damaged = damaged.resolve()
        original.relative_to(lab)
        damaged.relative_to(lab)
        raw = damaged.read_bytes()
        damage_hash = sha(raw)
        original_hash = sha(original.read_bytes())
        if (damage_hash, original_hash) != (old["damaged_sha256"], old["original_sha256"]):
            raise ValueError(f"Input hashes changed: {case}")
        probe, isolated = measure(lambda: png_stored_suffix.recover_huffman(raw))
        if probe.get("rejection") != old.get("rejection"):
            raise ValueError(f"Abstention changed: {case}")
        def engine(phase):
            return registry.recover_candidates(damaged, out / phase / case, sandbox_root=lab)
        legacy = [name for name in registry._BY_EXTENSION[".png"] if name != STRATEGY]
        with patch.dict(registry._BY_EXTENSION, {".png": legacy}):
            baseline, baseline_cost = measure(lambda: engine("baseline"))
        integrated, integrated_cost = measure(lambda: engine("integrated"))
        if baseline["input_sha256"] != damage_hash or integrated["input_sha256"] != damage_hash:
            raise ValueError(f"Engine snapshot differs: {case}")
        def signature(report):
            return [{k: v for k, v in candidate.items() if k not in ("candidate_path", "selected_best")}
                    for candidate in report["candidates"] if candidate["strategy"] != STRATEGY]
        if signature(baseline) != signature(integrated):
            raise ValueError(f"Prior candidate changed: {case}")
        before = next((c for c in baseline["candidates"] if c["selected_best"]), {})
        selected = next((c for c in integrated["candidates"] if c["selected_best"]), {})
        if before.get("sha256") != old["baseline_sha256"]:
            raise ValueError(f"Prior selection changed: {case}")
        emitted = [c for c in integrated["candidates"] if c["strategy"] == STRATEGY]
        if len(emitted) != int("png" in probe):
            raise ValueError(f"Unexpected candidate count: {case}")
        candidate = emitted[0] if emitted else {}
        if candidate:
            prior_png = Path(trial["candidate"]).resolve()
            prior_png.relative_to(lab)
            evidence = candidate["evidence"]
            if (sha(prior_png.read_bytes()) != candidate["sha256"] or
                sha(probe["png"]) != candidate["sha256"] or
                sha(Path(candidate["candidate_path"]).read_bytes()) != candidate["sha256"] or
                candidate["classification"] != "RECUPERACIÓN PARCIAL" or
                candidate["source_ranges"] != old["file_ranges"] or
                evidence["source_row_range"] != old["rows"] or
                evidence["final_block"] != old["final_block"] or evidence["source_adler32_verified"]):
                raise ValueError(f"Partial evidence changed: {case}")
        elif selected.get("sha256") != before.get("sha256"):
            raise ValueError(f"Selection changed after abstention: {case}")
        records.append(dict(
            case=case, group=trial["group"], original=str(original), original_sha256=original_hash,
            damaged_sha256=damage_hash, candidate=candidate.get("candidate_path"),
            rows=candidate.get("evidence", {}).get("source_row_range"),
            evidence=candidate.get("evidence"), baseline_candidate=before.get("candidate_path"),
            candidate_sha256=candidate.get("sha256"), baseline_sha256=before.get("sha256"),
            selected_strategy=selected.get("strategy"), selected_sha256=selected.get("sha256"),
            rejection=probe.get("rejection"), isolated=isolated, baseline=baseline_cost, integrated=integrated_cost,
        ))
    (out / "trials.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("lab", "previous", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    replay(args.lab.resolve(), args.previous.resolve(), args.output.resolve())
