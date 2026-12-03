"""Create a paired v4/v5 comparison without changing either source run."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "experiments" / "runs"
METRICS = (
    "opening_success",
    "readable_content",
    "semantically_useful",
    "structural_integrity",
    "fidelity_percent",
    "identical_sha256",
)


def load_trials(path: Path) -> dict[tuple[str, str, int], dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        return {
            (row["reference"], row["profile"], int(row["trial"])): row
            for row in rows
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v4-run", default="stage4-20261203-v1")
    parser.add_argument("--v5-run", default="stage5-20261203-v1")
    args = parser.parse_args()
    v4_path = RUNS / args.v4_run / "trials.csv"
    v5_root = RUNS / args.v5_run
    v5_path = v5_root / "trials.csv"
    if not v4_path.is_file() or not v5_path.is_file():
        parser.error("both run directories must contain trials.csv")

    v4, v5 = load_trials(v4_path), load_trials(v5_path)
    shared = sorted(v4.keys() & v5.keys())
    if not shared:
        parser.error("no paired reference/profile/trial keys found")

    comparison = []
    for key in shared:
        old, new = v4[key], v5[key]
        same_damage = old["damaged_copy_sha256"] == new["damaged_copy_sha256"]
        row = {
            "reference": key[0], "format": old["format"], "profile": key[1],
            "trial": key[2], "same_damage_sha256": same_damage,
            "v4_damage_sha256": old["damaged_copy_sha256"],
            "v5_damage_sha256": new["damaged_copy_sha256"],
        }
        for metric in METRICS:
            before, after = old[metric], new[metric]
            row[f"v4_{metric}"] = before
            row[f"v5_{metric}"] = after
            if metric == "fidelity_percent":
                row[f"delta_{metric}"] = round(float(after or 0) - float(before or 0), 4)
            else:
                row[f"delta_{metric}"] = int(after == "True") - int(before == "True")
        comparison.append(row)

    compare_path = v5_root / "comparison-v4.csv"
    with compare_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(comparison[0]))
        writer.writeheader()
        writer.writerows(comparison)

    paired = [row for row in comparison if row["same_damage_sha256"]]
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in paired:
        groups[(row["format"], row["profile"])].append(row)
    summary = []
    for (format_name, profile), rows in sorted(groups.items()):
        entry = {
            "format": format_name, "profile": profile, "paired_trials": len(rows),
            "damage_hash_match_percent": 100.0,
        }
        for metric in METRICS:
            old_name = f"v4_median_fidelity_percent" if metric == "fidelity_percent" else f"v4_{metric}_percent"
            new_name = f"v5_median_fidelity_percent" if metric == "fidelity_percent" else f"v5_{metric}_percent"
            entry[old_name] = round(
                100 * sum(row[f"v4_{metric}"] == "True" for row in rows) / len(rows), 2
            ) if metric != "fidelity_percent" else round(
                median(float(row[f"v4_{metric}"] or 0) for row in rows), 4
            )
            entry[new_name] = round(
                100 * sum(row[f"v5_{metric}"] == "True" for row in rows) / len(rows), 2
            ) if metric != "fidelity_percent" else round(
                median(float(row[f"v5_{metric}"] or 0) for row in rows), 4
            )
            entry[f"median_delta_{metric}"] = round(
                median(float(row[f"delta_{metric}"]) for row in rows), 4
            )
        summary.append(entry)
    summary_path = v5_root / "comparison-v4-summary.csv"
    with summary_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)

    print(
        f"Paired {len(paired)}/{len(shared)} samples with identical damage hashes; "
        f"wrote {compare_path.name} and {summary_path.name}."
    )


if __name__ == "__main__":
    main()
