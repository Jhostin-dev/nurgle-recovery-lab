"""Compare two complete matrix runs; re-hash current damaged copies on disk."""
import argparse
import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "experiments" / "runs"
FIELDS = ("opening_success", "readable_content", "semantically_useful", "structural_integrity",
          "fidelity_percent", "identical_sha256", "elapsed_seconds", "python_tracemalloc_peak_bytes",
          "external_open_success", "zip_exact_entry_content_percent")


def index(path):
    with path.open(encoding="utf8", newline="") as stream:
        result = {}
        for row in csv.DictReader(stream):
            key = tuple(row[k] for k in ("reference", "profile", "trial"))
            if key in result:
                raise ValueError(f"Duplicate trial {key}")
            result[key] = row
    return result


def compare(previous, current):
    old, new = (index(root / "trials.csv") for root in (previous, current))
    if not old or old.keys() != new.keys():
        raise ValueError("Matrix trial sets differ or are empty")
    pairs = []
    for key, row in new.items():
        name, profile, trial = key
        ext = row["format"]
        case = f"{Path(name).stem}-{ext[1:]}--{profile}--t{trial}{ext}"
        actual = hashlib.sha256((current / "damaged" / case).read_bytes()).hexdigest()
        prior = old[key]
        if actual != row["damaged_copy_sha256"] or actual != prior["damaged_copy_sha256"]:
            raise ValueError(f"Damaged input differs for {case}")
        pair = dict(reference=name, profile=profile, trial=trial, damaged_sha256=actual)
        for metric in FIELDS:
            for label, source in (("before", prior), ("after", row)):
                pair[f"{label}_{metric}"] = source[metric]
        pairs.append(pair)
    with (current / "paired.csv").open("x", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=pairs[0])
        writer.writeheader()
        writer.writerows(pairs)
    print(f"{len(pairs)} identical damaged inputs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    args = parser.parse_args()
    if not args.run_id or Path(args.run_id).name != args.run_id or args.run_id in (".", ".."):
        parser.error("Expected a run directory name")
    compare(ROOT / "stage5-png-matrix-20261203-v1", ROOT / args.run_id)
