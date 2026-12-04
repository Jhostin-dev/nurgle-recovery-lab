"""Replay saved stage 9 inputs and compare prototype and registry outputs."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import statistics
import time
import tracemalloc

from nurgle_recovery_lab.recovery import png_stored_suffix, registry

STRATEGY = "png-stored-suffix"


def measure(callback):
    tracemalloc.start()
    start = time.perf_counter()
    try:
        result = callback()
        return result, time.perf_counter() - start, tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replay(lab, previous, output, group):
    output.mkdir()
    records = []
    old_trials = json.loads((previous / "trials.json").read_text(encoding="utf8"))
    for old in old_trials:
        case = old["case"]
        if re.fullmatch(r"[a-zA-Z0-9_-]+", case) is None:
            raise ValueError(f"Invalid case name: {case}")
        original = Path(old["original"]).resolve()
        original.relative_to(lab)
        if group == "historical":
            damaged = lab / "experiments/runs/stage7-general-v1/damaged" / f"{case}.png"
        else:
            damaged = previous / f"{case}-damaged.png"
        damaged = damaged.resolve()
        damaged.relative_to(lab)
        raw = damaged.read_bytes()
        if sha(raw) != old["damaged_sha256"] or sha(original.read_bytes()) != old["original_sha256"]:
            raise ValueError(f"Input hashes changed: {case}")
        probe, isolated_s, isolated_peak = measure(lambda: png_stored_suffix.recover(raw))

        def run(folder):
            return registry.recover_candidates(damaged, output / folder / case, sandbox_root=lab)

        with_strategy = registry._BY_EXTENSION[".png"]
        registry._BY_EXTENSION[".png"] = [name for name in with_strategy if name != STRATEGY]
        try:
            baseline, baseline_s, baseline_peak = measure(lambda: run("baseline"))
        finally:
            registry._BY_EXTENSION[".png"] = with_strategy
        report, integrated_s, integrated_peak = measure(lambda: run("integrated"))
        best = next((a for a in report["candidates"] if a["selected_best"]), {})
        base_best = next((a for a in baseline["candidates"] if a["selected_best"]), {})
        candidate = next((a for a in report["candidates"] if a["strategy"] == STRATEGY), {})
        if base_best.get("sha256") != old["baseline_sha256"]:
            raise ValueError(f"Prior selected output changed: {case}")
        if candidate.get("sha256") != old.get("candidate_sha256") or (
            sha(probe["png"]) if "png" in probe else None
        ) != candidate.get("sha256") or probe.get("rejection") != old.get("rejection"):
            raise ValueError(f"Prototype and integration differ: {case}")
        if not candidate and best.get("sha256") != base_best.get("sha256"):
            raise ValueError(f"Ranking changed on abstention: {case}")
        if candidate and (candidate["source_ranges"] != probe["file_ranges"] or
                          candidate["classification"] != "RECUPERACIÓN PARCIAL" or
                          candidate["evidence"]["source_row_range"] != old["rows"] or
                          candidate["evidence"]["source_adler32_verified"] or
                          not candidate["format_open_success"]):
            raise ValueError(f"Partial evidence changed: {case}")
        records.append(dict(
            case=case, original=old["original"], damaged_sha256=report["input_sha256"],
            candidate=candidate.get("candidate_path"), rows=old.get("rows"),
            baseline_candidate=base_best.get("candidate_path"), rejection=probe.get("rejection"),
            selected_strategy=best.get("strategy"), candidate_sha256=candidate.get("sha256"),
            baseline_sha256=base_best.get("sha256"), selected_sha256=best.get("sha256"),
            isolated_s=isolated_s, isolated_peak=isolated_peak,
            baseline_s=baseline_s, baseline_peak=baseline_peak,
            integrated_s=integrated_s, integrated_peak=integrated_peak,
        ))
    (output / "trials.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf8")
    print(group, len(records), Counter(row["selected_strategy"] for row in records))
    for label in ("isolated", "baseline", "integrated"):
        print(label, "median ms", round(1000 * statistics.median(r[label + "_s"] for r in records), 3),
              "max bytes", max(r[label + "_peak"] for r in records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("lab", "previous", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("group", choices=("development", "validation", "historical"))
    args = parser.parse_args()
    lab, previous, output = (path.resolve() for path in (args.lab, args.previous, args.output))
    output.relative_to(lab / "experiments/runs")
    previous.relative_to(lab / "work")
    replay(lab, previous, output, args.group)
