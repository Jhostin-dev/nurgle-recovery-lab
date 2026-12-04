"""Replay stage 7 PNG inputs or build seeded, localized damage probes."""

import argparse
import csv
import hashlib
import json
import sys
import time
import tracemalloc
from pathlib import Path

from nurgle_recovery_lab.recovery.registry import recover_candidates

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from test_stage8_png import fixture


def digest(data):
    return hashlib.sha256(data).hexdigest()


def historical(lab):
    run = lab / "experiments/runs/stage7-general-v1"
    refs = lab / "experiments/runs/stage2-seed20261203-v3/references"
    with (run / "trials.csv").open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["format"] != ".png":
                continue
            name = row["reference"]
            case = f"{Path(name).stem}-png--{row['profile']}--t{row['trial']}"
            original = run / "references" / name
            if not original.exists():
                original = refs / name
            damaged = run / "damaged" / f"{case}.png"
            if digest(damaged.read_bytes()) != row["damaged_copy_sha256"]:
                raise ValueError(f"Different damaged bytes: {case}")
            yield case, original, damaged, row["readable_content"] == "True"


def probes(folder):
    data = folder / "inputs"
    data.mkdir()
    for width, height, channels, rows, seed, level in (
        (384, 256, 3, 111, 8311, 1), (1024, 768, 4, 305, 8329, 6),
        (1280, 960, 1, 419, 8353, 9),
    ):
        for variant in ("split", "single", "first-crc", "geometry"):
            original, damaged = fixture(width, height, channels, rows, seed, level, variant != "single")
            if variant in ("first-crc", "geometry"):
                offset = 16 if variant == "geometry" else 41 + int.from_bytes(damaged[33:37], "big")
                damaged = damaged[:offset] + bytes([damaged[offset] ^ 1]) + damaged[offset+1:]
            case = f"{seed}-{variant}"
            ref, bad = (data / f"{case}-{suffix}.png" for suffix in ("reference", "damaged"))
            ref.write_bytes(original)
            bad.write_bytes(damaged)
            yield case, ref, bad, None


def run(lab, output, mode):
    output.mkdir()
    rows = []
    for name, original, damaged, baseline_readable in (
        probes(output) if mode == "probes" else historical(lab)
    ):
        tracemalloc.start()
        start = time.perf_counter()
        try:
            report = recover_candidates(damaged, output / name, sandbox_root=lab)
            seconds = time.perf_counter() - start
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        best = next((a for a in report["candidates"] if a["selected_best"]), {})
        evidence = best.get("evidence", {})
        rows.append(dict(case=name, reference=str(original.relative_to(lab)),
                         reference_sha256=digest(original.read_bytes()),
                         damage_sha256=report["input_sha256"], historical_readable=baseline_readable,
                         candidate=str(Path(best["candidate_path"]).relative_to(lab)) if best else "",
                         candidate_sha256=best.get("sha256"), readable=best.get("readable_content", False),
                         structural=best.get("format_open_success", False),
                         crc_backed_rows=evidence.get("crc_backed_rows", 0),
                         candidates=len(report["candidates"]), seconds=seconds, traced_peak_bytes=peak))
    (output / "trials.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("mode", choices=("probes", "historical"))
    args = parser.parse_args()
    lab = args.lab.resolve()
    output = args.output.resolve()
    output.relative_to(lab / "experiments/runs")
    run(lab, output, args.mode)
