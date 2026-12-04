"""Extensible strategy registry, path confinement and candidate scoring."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import struct
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import csv_file, json_file, pdf_file, png_crc_prefix, png_file, png_single_idat, text_file, zip_file
from . import png_stored_suffix


@dataclass(frozen=True)
class RecoveryArtifact:
    filename: str
    extension: str
    data: bytes
    content_units: tuple
    source_ranges: tuple[tuple[int, int], ...]
    source_bytes_verified: int
    evidence: dict
    note: str
    structure_hint: bool | None = None
    readable_hint: bool | None = None
    structured_content_preserved: bool = False


@dataclass(frozen=True)
class Strategy:
    name: str
    extensions: tuple[str, ...]
    recover: Callable[[Path], list[RecoveryArtifact]] | None = None
    recover_snapshot: Callable[[Path, bytes], list[RecoveryArtifact]] | None = None


_STRATEGIES: dict[str, Strategy] = {}
_BY_EXTENSION: dict[str, list[str]] = {}


def register_strategy(strategy: Strategy) -> None:
    """Register an independent recovery strategy; duplicate names are rejected."""
    name = strategy.name.strip()
    extensions = tuple(ext.lower() for ext in strategy.extensions)
    if not name or name in _STRATEGIES:
        raise ValueError(f"strategy name is empty or already registered: {name!r}")
    if not extensions or any(not ext.startswith(".") or "/" in ext or "\\" in ext for ext in extensions):
        raise ValueError("strategy extensions must be simple suffixes such as .txt")
    if (strategy.recover is None) == (strategy.recover_snapshot is None):
        raise ValueError("strategy must specify exactly one recovery callback")
    strategy = Strategy(name, extensions, strategy.recover, strategy.recover_snapshot)
    _STRATEGIES[name] = strategy
    for ext in extensions:
        _BY_EXTENSION.setdefault(ext, []).append(name)


def _legacy(extension: str, handler: Callable[[Path], dict], strategy_name: str) -> Callable[[Path], list[RecoveryArtifact]]:
    def run(path: Path) -> list[RecoveryArtifact]:
        result = handler(path)
        ranges = tuple((a, b) for a, b in result.get("source_ranges", []))
        source_bytes = result.get("source_bytes_verified", sum(max(0, b - a) for a, b in ranges))
        if not result.get("content_units"):
            return []
        return [RecoveryArtifact(
            filename=f"{path.stem}-{strategy_name}{extension}", extension=extension, data=result["data"],
            content_units=tuple(result.get("content_units", ())), source_ranges=ranges,
            source_bytes_verified=source_bytes, evidence={"source_ranges": [list(r) for r in ranges], "method_note": result.get("note")},
            note=result.get("note", ""), structured_content_preserved=bool(result.get("preserves_associations", False)),
        )]
    return run


def _format_artifacts(module, path: Path) -> list[RecoveryArtifact]:
    result = module.recover(path)
    artifacts = []
    for item in result.get("artifacts", []):
        ranges = tuple((a, b) for a, b in item.get("source_ranges", []))
        artifacts.append(RecoveryArtifact(
            filename=item["filename"], extension=item["extension"], data=item["data"],
            content_units=tuple(item.get("content_units", ())), source_ranges=ranges,
            source_bytes_verified=int(item.get("source_bytes_verified", sum(max(0, b - a) for a, b in ranges))),
            evidence=item.get("evidence", {}), note=item.get("note", ""),
            structure_hint=item.get("structurally_valid"), readable_hint=item.get("readable"),
        ))
    return artifacts


def _png_suffix_artifacts(path: Path, data: bytes, result: dict, kind: str) -> list[RecoveryArtifact]:
    if "png" not in result:
        return []
    width, height = struct.unpack_from(">II", data, 16)
    start, stop = result["rows"]
    ranges = tuple(tuple(span) for span in result["file_ranges"])
    evidence = {
        "artifact_scope": "partial-image",
        "source_dimensions": [width, height],
        "crop_dimensions": [width, stop - start],
        "source_row_range": [start, stop],
        "vertical_offset": start,
        "crc_backed_rows": stop - start,
        "pixel_count": width * (stop - start),
        "source_crc_intervals": [
            {"range": list(span), "idat_crc32_matches": True} for span in ranges
        ],
        "source_decoded_range": result["decoded_range"],
        "header_ranges_in_zlib": result["header_ranges_in_zlib"],
        "filters": result["filters"],
        "filter_dependency": result["filter_dependency"],
        "source_adler32_verified": result["source_adler32_verified"],
        "full_pixel_content": False,
        "pixel_data_verification": result["evidence"],
    }
    if "final_block" in result:
        evidence["final_block"] = result["final_block"]
    return [RecoveryArtifact(
        filename=f"{path.stem[:120]}-{kind}-suffix.png", extension=".png",
        data=result["png"], content_units=(f"{width}x{stop - start}",),
        source_ranges=ranges, source_bytes_verified=sum(b - a for a, b in ranges),
        evidence=evidence,
        note=f"Partial PNG from {kind} blocks after a gap. Source IDAT checksums support the "
             "exported ranges. Source Adler-32 and original pixel identity are unverified.",
    )]


def _stored_suffix_artifacts(path: Path, data: bytes) -> list[RecoveryArtifact]:
    return _png_suffix_artifacts(path, data, png_stored_suffix.recover(data), "stored")


def _huffman_suffix_artifacts(path: Path, data: bytes) -> list[RecoveryArtifact]:
    return _png_suffix_artifacts(path, data, png_stored_suffix.recover_huffman(data), "huffman")


register_strategy(Strategy("txt-fragments", (".txt",), _legacy(".txt", text_file.recover, "fragments")))
register_strategy(Strategy("csv-rows", (".csv",), _legacy(".csv", csv_file.recover, "rows")))
register_strategy(Strategy("json-values", (".json",), _legacy(".json", json_file.recover, "values")))
register_strategy(Strategy("json-object-pairs", (".json",), _legacy(".json", json_file.recover_object_pairs, "object-pairs")))
register_strategy(Strategy("png-chunks-and-pixels", (".png",), lambda p: _format_artifacts(png_file, p)))
register_strategy(Strategy("png-single-idat", (".png",), lambda p: _format_artifacts(png_single_idat, p)))
register_strategy(Strategy("png-crc-prefix", (".png",), lambda p: _format_artifacts(png_crc_prefix, p)))
register_strategy(Strategy("png-stored-suffix", (".png",), recover_snapshot=_stored_suffix_artifacts))
register_strategy(Strategy("png-huffman-suffix", (".png",), recover_snapshot=_huffman_suffix_artifacts))
register_strategy(Strategy("pdf-objects-and-text", (".pdf",), lambda p: _format_artifacts(pdf_file, p)))
register_strategy(Strategy("zip-entries", (".zip",), lambda p: _format_artifacts(zip_file, p)))


def _inside(path: Path, root: Path) -> Path:
    resolved_root = root.resolve()
    resolved_path = path.resolve(strict=False)
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError(f"path is outside the authorized lab root: {path}") from exc
    return resolved_path


def _allowed_source(path: Path, root: Path) -> bool:
    for relative in ("fixtures", "experiments/runs", "recovered", "work"):
        try:
            path.relative_to((root / relative).resolve())
            return True
        except ValueError:
            continue
    return False


def _text_metrics(data: bytes) -> tuple[bool, float, int]:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return False, 0.0, 0
    if not text or "\x00" in text:
        return False, 0.0, 0
    printable = sum(ch.isprintable() or ch in "\r\n\t" for ch in text)
    words = re.findall(r"[^\W_]{2,}", text, flags=re.UNICODE)
    ratio = printable / len(text)
    word_score = min(1.0, len(words) / max(1, len(text) / 24))
    return ratio >= 0.90, round(ratio * word_score, 4), len(text)


def _validate_output(extension: str, data: bytes, structure_hint: bool | None) -> tuple[bool | None, bool, float, int]:
    if extension == ".png":
        result = png_file.validate(data)
        return result["valid"], result["valid"] and result.get("decoded_rows", 0) > 0, 1.0 if result["valid"] else 0.0, result.get("pixel_bytes", 0)
    if extension == ".pdf":
        result = pdf_file.validate(data)
        return result["valid"], result["valid"] and result.get("text_strings", 0) > 0, 1.0 if result.get("text_strings", 0) else 0.0, result.get("text_strings", 0)
    if extension == ".zip":
        try:
            with zipfile.ZipFile(__import__("io").BytesIO(data)) as archive:
                infos = archive.infolist()
                if len(infos) > zip_file.MAX_ENTRIES or sum(i.file_size for i in infos) > zip_file.MAX_TOTAL:
                    return False, False, 0.0, 0
                # Module already extracts and validates each entry; this is archive openness only.
                return True, bool(infos), 1.0 if infos else 0.0, len(infos)
        except (OSError, zipfile.BadZipFile, RuntimeError):
            return False, False, 0.0, 0
    if extension == ".json":
        try:
            value = json.loads(data.decode("utf-8"))
            units = list(json_file._flatten(value))
            return True, bool(units), 1.0 if units else 0.0, len(units)
        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
            return False, False, 0.0, 0
    if extension == ".csv":
        if b"\0" in data:
            return False, False, 0.0, 0
        try:
            rows = [row for row in csv.reader(io.StringIO(data.decode("utf-8"), newline=""), strict=True) if row]
            valid = bool(rows) and len({len(row) for row in rows}) == 1
            return valid, valid, 1.0 if valid else 0.0, sum(len(row) for row in rows)
        except (UnicodeDecodeError, csv.Error):
            return False, False, 0.0, 0
    if extension == ".txt":
        readable, score, chars = _text_metrics(data)
        return readable, readable, score, chars
    readable, score, chars = _text_metrics(data)
    if structure_hint is True:
        return True, readable, score, chars
    return None, readable, score, chars


def _detect_suffix(data: bytes, fallback: str) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"%PDF-"):
        return ".pdf"
    if data.startswith(b"PK\x03\x04") or data.startswith(b"PK\x05\x06"):
        return ".zip"
    return fallback.lower()


def _confidence(strategy, evidence, ranges, *, unchanged, preferred_copy, valid, readable):
    """Separate candidate scope, structural checks and source provenance."""
    if unchanged:
        scope = "whole_input_copy"
    elif (evidence.get("artifact_scope") == "partial-image" or evidence.get("crc_backed_rows")
          or evidence.get("entry_name") is not None or strategy in ("csv-rows", "pdf-objects-and-text")):
        scope = "partial_or_derived"
    else:
        scope = "candidate"
    if preferred_copy:
        integrity = ("classic_xref_and_stream_checks" if evidence.get("classic_xref_copy_checks_passed")
                     else "zip_member_size_and_crc_checks")
    elif evidence.get("crc_backed_rows") or evidence.get("crc32_valid") or evidence.get("all_entry_crcs_valid"):
        integrity = "checksum_evidence"
    elif evidence.get("zlib_stream_verified"):
        integrity = "zlib_checksum_evidence"
    else:
        integrity = "not_established"
    return {
        "scope": scope,
        "integrity_evidence": integrity,
        "has_source_ranges": bool(ranges),
        "structurally_valid": valid,
        "readable": readable,
        "reference_match": None,
    }


def recover_candidates(input_path: str | Path, output_dir: str | Path, *, sandbox_root: str | Path | None = None) -> dict:
    """Run format strategies independently, preserve each output and rank candidates.

    The command-line path is confined to synthetic/lab directories. `sandbox_root`
    exists for isolated tests; callers should not expose it as a user option.
    """
    source_raw = Path(input_path)
    root = Path(sandbox_root).resolve() if sandbox_root is not None else Path(__file__).resolve().parents[3]
    if source_raw.is_symlink():
        raise ValueError("input symlinks are rejected")
    source = _inside(source_raw, root)
    if not source.is_file():
        raise FileNotFoundError(source)
    if sandbox_root is None and not _allowed_source(source, root):
        raise ValueError("input must be inside fixtures, experiment runs, recovered, or work")
    out_root = _inside(Path(output_dir), root)
    allowed_outputs = ["recovered", "experiments/runs", "work"]
    if sandbox_root is None and not any(_is_relative_to(out_root, (root / d).resolve()) for d in allowed_outputs):
        raise ValueError("output must be inside recovered, experiment runs, or work")
    out_root.mkdir(parents=True, exist_ok=True)
    report_path = out_root / "recovery_report.json"
    if report_path.exists():
        raise FileExistsError(f"Refusing to overwrite recovery report: {report_path}")

    source_bytes = source.read_bytes()
    input_hash = hashlib.sha256(source_bytes).hexdigest()
    suffix = _detect_suffix(source_bytes[:16], source.suffix.lower())
    strategy_names = _BY_EXTENSION.get(suffix, [])
    candidates = []
    for strategy_name in strategy_names:
        strategy = _STRATEGIES[strategy_name]
        strategy_dir = out_root / "candidates" / strategy.name
        strategy_dir.mkdir(parents=True, exist_ok=True)
        if strategy.recover_snapshot is not None:
            artifacts = strategy.recover_snapshot(source, source_bytes)
        else:
            assert strategy.recover is not None
            artifacts = strategy.recover(source)
        for index, artifact in enumerate(artifacts, 1):
            name = Path(artifact.filename).name
            name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip(" .")[:160]
            if not name or name in {".", ".."}:
                name = f"artifact-{index:03d}{artifact.extension}"
            target = _inside(strategy_dir / name, root)
            if not _is_relative_to(target, strategy_dir.resolve()):
                raise ValueError("strategy proposed an unsafe output path")
            with target.open("xb") as stream:
                stream.write(artifact.data)
            format_valid, readable, readability_score, content_size = _validate_output(artifact.extension, artifact.data, artifact.structure_hint)
            if artifact.structure_hint is False:
                format_valid = False
            evidence = artifact.evidence
            container_verified = any(bool(evidence.get(key)) for key in ("crc32_valid", "all_entry_crcs_valid", "zlib_stream_verified", "full_pixel_content"))
            unchanged = artifact.extension == source.suffix.lower() and hashlib.sha256(artifact.data).hexdigest() == input_hash
            preferred_copy = unchanged and format_valid is True and (
                (artifact.extension == ".pdf" and evidence.get("classic_xref_copy_checks_passed") is True)
                or (artifact.extension == ".zip" and evidence.get("all_entry_crcs_valid") is True
                    and evidence.get("portable_member_paths") is True)
            )
            classification = "RECUPERACIÓN FUNCIONAL" if format_valid is True and readable else "RECUPERACIÓN PARCIAL" if artifact.data and (readable or container_verified) else "NO RECUPERABLE"
            if unchanged and format_valid is True:
                classification = "ENTRADA VÁLIDA; COPIA SIN CAMBIOS"
            if evidence.get("artifact_scope") == "partial-image" and format_valid is True and readable:
                classification = "RECUPERACIÓN PARCIAL"
            candidates.append({
                "strategy": strategy.name, "candidate_path": str(target), "extension": artifact.extension,
                "sha256": hashlib.sha256(artifact.data).hexdigest(), "size_bytes": len(artifact.data),
                "format_open_success": format_valid, "readable_content": readable,
                "readability_score": readability_score, "content_size": content_size,
                "source_bytes_verified": artifact.source_bytes_verified,
                "source_ranges": [list(r) for r in artifact.source_ranges],
                "structured_content_preserved": artifact.structured_content_preserved,
                "container_integrity_verified": container_verified,
                "classification": classification, "input_unchanged_copy": unchanged,
                "preferred_whole_input_copy": preferred_copy,
                "forensic_confidence": _confidence(
                    strategy.name, evidence, artifact.source_ranges, unchanged=unchanged,
                    preferred_copy=preferred_copy, valid=format_valid, readable=readable,
                ),
                "note": artifact.note, "evidence": evidence,
            })

    def _tier(candidate: dict) -> tuple:
        return (
            candidate["format_open_success"] is True,
            candidate["readable_content"],
            candidate["container_integrity_verified"],
        )

    tier_peaks: dict[tuple, tuple[int, int]] = {}
    for candidate in candidates:
        tier_key = _tier(candidate)
        prev_units, prev_bytes = tier_peaks.get(tier_key, (0, 0))
        tier_peaks[tier_key] = (
            max(prev_units, candidate["content_size"]),
            max(prev_bytes, candidate["source_bytes_verified"]),
        )

    def rank(candidate: dict) -> tuple:
        tier_key = _tier(candidate)
        max_units, max_bytes = tier_peaks[tier_key]
        # Prefer structure preservation only when it retains >= 80% of the tier's
        # recoverable units or verified source bytes.
        keeps_comparable_content = candidate["structured_content_preserved"] and (
            (max_units > 0 and candidate["content_size"] * 10 >= max_units * 8)
            or (max_bytes > 0 and candidate["source_bytes_verified"] * 10 >= max_bytes * 8)
        )
        return (
            candidate["preferred_whole_input_copy"],
            *tier_key,
            bool(candidate["evidence"].get("crc_backed_rows")),
            keeps_comparable_content,
            candidate["content_size"],
            candidate["source_bytes_verified"],
            candidate["extension"] == source.suffix.lower(),
        )

    best = max(candidates, key=rank) if candidates else None
    for candidate in candidates:
        candidate["selected_best"] = candidate is best
    report = {
        "input_path": str(source), "input_size_bytes": len(source_bytes), "input_sha256": input_hash,
        "detected_format": suffix.lstrip("."), "strategies_run": strategy_names,
        "candidate_count": len(candidates), "best_candidate": best["candidate_path"] if best else None,
        "best_candidate_selection": "eligible whole PDF/ZIP copy, validity, readable content, verified container evidence, CRC-backed rows, comparable-coverage structure, content size, preserved source bytes, then native suffix",
        "full_recovery_verified": False,
        "recovery_outcome": ("abstained" if not candidates else
                             "readable_candidate" if any(c["readable_content"] for c in candidates)
                             else "no_readable_candidate"),
        "candidates": candidates,
    }
    with report_path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    return report


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False
