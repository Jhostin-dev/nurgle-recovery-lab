"""Evaluate the isolated Huffman probe and replay the historical baseline."""
import hashlib
import json
from pathlib import Path
import sys
import time
import tracemalloc
import zlib

from nurgle_recovery_lab.recovery import png_file, png_stored_suffix, registry

CHECKOUT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CHECKOUT / "tests"))
from test_stage11_png import fixture


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cases(lab, out):
    for group, seed in (("development", 11501), ("validation", 11821)):
        for index, (width, height, channels) in enumerate(((384, 256, 3), (1024, 768, 4), (1280, 960, 1))):
            for label, strategy in (("fixed", zlib.Z_FIXED), ("dynamic", zlib.Z_DEFAULT_STRATEGY)):
                variants = ("internal", "external", "table", "boundary", "truncated", "literal") if not index else ("internal",)
                for variant in variants:
                    case = f"{group}-{index}-{label}-{variant}"
                    original, damaged, _, flags = fixture(width, height, channels, seed + index, strategy, variant)
                    ref, bad = (out / f"{case}-{name}.png" for name in ("original", "damaged"))
                    ref.write_bytes(original)
                    bad.write_bytes(damaged)
                    yield group, case, ref, bad, flags, variant, None
    archive = json.loads((CHECKOUT / "reports/stage10-png-integration-results.json").read_text(encoding="utf8"))
    for old in archive["historical"]["trials"]:
        case = old["case"]
        name = case.split("--")[0].removesuffix("-png") + ".png"
        ref = CHECKOUT / "experiments/runs/stage2-seed20261203-v3/references" / name
        if not ref.exists():
            ref = CHECKOUT / "experiments/runs/stage4-20261203-v1/references" / name
        bad = lab / "experiments/runs/stage7-general-v1/damaged" / f"{case}.png"
        yield "historical", case, ref, bad, None, None, old


def run(lab, out):
    out.relative_to(lab / "experiments/runs")
    out.mkdir()
    records = []
    for group, case, original, damaged, flags, variant, old in cases(lab, out):
        raw = damaged.read_bytes()
        damage_hash = hashlib.sha256(raw).hexdigest()
        if old and old["damaged_sha256"] != damage_hash:
            raise ValueError(f"Historical input differs: {case}")
        tracemalloc.start()
        started = time.perf_counter()
        try:
            result = png_stored_suffix.recover_huffman(raw)
            seconds = time.perf_counter() - started
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        crop = result.pop("png", None)
        if variant in ("internal", "literal") and crop is None:
            print("Abstained on", case, flags, result["rejection"])
        if variant in ("external", "table", "boundary", "truncated") and crop is not None:
            raise ValueError(f"Negative control emitted a crop: {case}")
        candidate = None
        if crop is not None:
            if not png_file.validate(crop)["valid"]:
                raise ValueError(f"PNG validator rejected crop: {case}")
            target = out / f"{case}-suffix.png"
            target.write_bytes(crop)
            candidate = str(target)
        report = registry.recover_candidates(damaged, out / "baseline" / case, sandbox_root=lab)
        best = next((c for c in report["candidates"] if c["selected_best"]), {})
        if old and old["selected_sha256"] != best.get("sha256"):
            raise ValueError(f"Stage 10 output differs: {case}")
        records.append(dict(group=group, case=case, original=str(original), original_sha256=sha(original),
                            damaged_sha256=damage_hash, baseline_candidate=best.get("candidate_path"),
                            baseline_sha256=best.get("sha256"), candidate=candidate, first_block_flags=flags,
                            variant=variant, seconds=seconds, traced_peak_bytes=peak, **result))
    (out / "trials.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    run(*(Path(arg).resolve() for arg in sys.argv[1:]))
