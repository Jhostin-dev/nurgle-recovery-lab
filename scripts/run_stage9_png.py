"""Measure the isolated stored-block PNG experiment on synthetic data."""

import argparse
import json
import sys
import time
import tracemalloc
from pathlib import Path

from nurgle_recovery_lab.recovery import png_file, png_stored_suffix, registry
from run_stage8_png import digest, historical

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from test_stage9_png import fixture


def inputs(lab, output, group):
    if group == "historical":
        for case, original, damaged, before in historical(lab):
            yield case, original, damaged, before
        return
    for index, (width, height, channels) in enumerate(((384, 256, 3), (1024, 768, 4), (1280, 960, 1))):
        seed = (9137 if group == "development" else 10243) + index
        variants = ("middle", "header", "zlib", "trailer", "tail", "single") if index == 0 else ("middle",)
        for variant in variants:
            case = f"{seed}-{variant}"
            original, damaged, _ = fixture(width, height, channels, seed, variant)
            ref, bad = (output / f"{case}-{label}.png" for label in ("original", "damaged"))
            ref.write_bytes(original)
            bad.write_bytes(damaged)
            yield case, ref, bad, None


def run(lab, output, group):
    output.mkdir()
    records = []
    for case, original, damaged, before in inputs(lab, output, group):
        raw = damaged.read_bytes()
        tracemalloc.start()
        started = time.perf_counter()
        try:
            result = png_stored_suffix.recover(raw)
            elapsed = time.perf_counter() - started
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        recovered = result.pop("png", None)
        record = dict(case=case, original=str(original), original_sha256=digest(original.read_bytes()),
                      damaged_sha256=digest(raw), before_readable=before,
                      seconds=elapsed, traced_peak_bytes=peak, **result)
        if recovered is not None:
            crop = output / f"{case}-suffix.png"
            crop.write_bytes(recovered)
            record.update(candidate=str(crop), candidate_sha256=digest(recovered),
                          structurally_valid=png_file.validate(recovered)["valid"])
        baseline = registry.recover_candidates(damaged, output / case, sandbox_root=lab)
        best = next((a for a in baseline["candidates"] if a["selected_best"]), {})
        record.update(baseline_candidate=best.get("candidate_path"),
                      baseline_sha256=best.get("sha256"), baseline_readable=bool(best.get("readable_content")))
        if before is not None and before != record["baseline_readable"]:
            raise ValueError(f"Historical baseline diverged: {case}")
        records.append(record)
    (output / "trials.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("group", choices=("development", "validation", "historical"))
    args = parser.parse_args()
    lab, output = args.lab.resolve(), args.output.resolve()
    output.relative_to(lab / "experiments/runs")
    run(lab, output, args.group)
