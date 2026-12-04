"""Compare the unchanged general benchmark against the latest stage 6 matrix."""

import argparse
import csv
import json
import statistics
from pathlib import Path

from compare_stage6 import ROOT, compare, index

BASELINE = "stage6-png-after-crc-v1"
COUNTS = ("opening_success", "readable_content", "semantically_useful",
          "structural_integrity", "identical_sha256", "external_open_success")
MEDIANS = ("fidelity_percent", "elapsed_seconds", "python_tracemalloc_peak_bytes",
           "zip_exact_entry_content_percent")


def summarize(previous: Path, current: Path) -> dict:
    old, new = (index(folder / "trials.csv") for folder in (previous, current))
    formats = sorted({row["format"] for row in new.values()})
    result = {}
    for extension in formats:
        keys = [key for key, row in new.items() if row["format"] == extension]
        summary = {"trials": len(keys)}
        for label, rows in (("before", old), ("after", new)):
            group = [rows[key] for key in keys]
            summary[label] = {
                field: sum(row[field] == "True" for row in group) for field in COUNTS
            }
            summary[label]["candidates"] = sum(int(row["candidate_count"]) for row in group)
            for field in MEDIANS:
                values = [float(row[field]) for row in group if row[field]]
                summary[label]["median_" + field] = round(statistics.median(values), 6) if values else None
        summary["regressions"] = {
            field: [key for key in keys if old[key][field] == "True" and new[key][field] != "True"]
            for field in COUNTS
        }
        summary["fidelity_decreases"] = [
            key for key in keys if old[key]["fidelity_percent"] and (
                not new[key]["fidelity_percent"] or
                float(new[key]["fidelity_percent"]) < float(old[key]["fidelity_percent"])
            )
        ]
        result[extension] = summary
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    args = parser.parse_args()
    if not args.run or Path(args.run).name != args.run or args.run in (".", "..", BASELINE):
        parser.error("provide a separate experiment directory name")
    previous, current = ROOT / BASELINE, ROOT / args.run
    compare(previous, current)
    with (current / "comparison-summary.json").open("x", encoding="utf8") as stream:
        json.dump(summarize(previous, current), stream, indent=2)
        stream.write("\n")
