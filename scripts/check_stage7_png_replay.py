"""Recheck the general matrix PNG candidate bytes after the buffer change."""

import csv
import hashlib
import json
import statistics
import time
import tracemalloc
from pathlib import Path

from nurgle_recovery_lab.recovery.registry import recover_candidates

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "experiments/runs/stage7-general-v1"
OUTPUT = ROOT / "experiments/runs/stage7-png-replay-v1"


def signature(report):
    return [(item["sha256"], item["selected_best"], item["readable_content"],
             item["format_open_success"]) for item in report["candidates"]]


def replay():
    with (RUN / "trials.csv").open(encoding="utf8", newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["format"] == ".png"]
    OUTPUT.mkdir()
    peaks = []
    seconds = []
    for row in rows:
        case = f"{Path(row['reference']).stem}-png--{row['profile']}--t{row['trial']}"
        damaged = RUN / "damaged" / f"{case}.png"
        if hashlib.sha256(damaged.read_bytes()).hexdigest() != row["damaged_copy_sha256"]:
            raise ValueError(f"Damage hash mismatch: {case}")
        prior = json.loads((RUN / "recovered" / case / "recovery_report.json").read_text(encoding="utf8"))
        tracemalloc.start()
        started = time.perf_counter()
        try:
            current = recover_candidates(damaged, OUTPUT / "recovered" / case, sandbox_root=ROOT)
            seconds.append(time.perf_counter() - started)
            peaks.append(tracemalloc.get_traced_memory()[1])
        finally:
            tracemalloc.stop()
        if signature(prior) != signature(current):
            raise ValueError(f"Candidate evidence changed: {case}")
    summary = dict(paired_inputs=len(rows), identical_candidate_lists=len(rows),
                   median_seconds=statistics.median(seconds), max_traced_bytes=max(peaks))
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf8")
    print(summary)


if __name__ == "__main__":
    replay()
