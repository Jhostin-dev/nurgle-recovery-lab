"""Compare stage 14 with the archived six-format matrix using identical inputs."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def index(rows):
    keyed = {(row["format"], row["profile"]): row for row in rows}
    if not keyed or len(keyed) != len(rows):
        raise ValueError("Empty matrix or duplicate cases")
    return keyed


def compare(before, after):
    before, after = index(before), index(after)
    if before.keys() != after.keys():
        raise ValueError("Trial set changed")
    records = []
    for key, old in before.items():
        new = after[key]
        for field in ("reference_sha256", "damaged_sha256", "modified_bytes", "damage"):
            if old[field] != new[field]:
                raise ValueError(f"Input differs for {key}: {field}")
        records.append({"format": key[0], "profile": key[1],
                        "reference_sha256": old["reference_sha256"], "damaged_sha256": old["damaged_sha256"],
                        "before": describe(old), "after": describe(new)})
    return records


def describe(row):
    return {
        "outcome": row["outcome"],
        "any_exact": row["any_exact"],
        "selected_exact": row["selected_exact"],
        "candidates": row["candidates"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    before = json.loads((ROOT / "reports/stage13-recovery-results.json").read_text(encoding="utf8"))
    after = json.loads(args.after.read_text(encoding="utf8"))
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(compare(before, after), stream, indent=2, ensure_ascii=False)
        stream.write("\n")
