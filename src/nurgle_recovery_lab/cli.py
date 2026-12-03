"""Small command line interface for the read-only analyzer."""

import argparse
import json

from .analyzer import analyze_file
from .recovery.registry import recover_candidates


def main() -> None:
    parser = argparse.ArgumentParser(prog="nrl", description="Binary triage and lab-confined recovery")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("analyze", "inspect"):
        command = sub.add_parser(name)
        command.add_argument("file")
    recovery = sub.add_parser("recover", help="run registered recovery strategies and save safe candidates")
    recovery.add_argument("file")
    recovery.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    if args.command == "recover":
        result = recover_candidates(args.file, args.out_dir)
    else:
        result = analyze_file(args.file)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
