"""Safe ZIP entry salvage with strict output names, size caps and CRC checks."""

from __future__ import annotations

import io
import re
import shutil
import stat
import struct
import subprocess
import zlib
import zipfile
from pathlib import Path

MAX_ARCHIVE = 64 * 1024 * 1024
MAX_ENTRY = 16 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MAX_ENTRIES = 5000
# Bound the linear fallback scan for stored entries with unsigned descriptors.
MAX_STORED_DESCRIPTOR_SCAN = 8 * 1024 * 1024
MAX_ORPHAN_CENTRAL_RUNS = 8
LOCAL = struct.Struct("<IHHHHHIIIHH")
CENTRAL = struct.Struct("<4s6H3I5H2I")
EOCD = struct.Struct("<4s4H2LH")
LOCAL_SIGNATURE = 0x04034B50
SUPPORTED_METHODS = {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def _flat_name(original: str, index: int) -> str:
    # Flatten both POSIX and Windows path separators; never join the original path.
    base = original.replace("\\", "/").rsplit("/", 1)[-1].strip(" .")
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", base)
    if not base or base in {".", ".."}:
        base = "unnamed.bin"
    stem = base.split(".", 1)[0].upper()
    if stem in RESERVED:
        base = "_" + base
    return f"entry-{index:04d}-{base[:120]}"


def _inflate_raw(data: bytes, limit: int) -> bytes | None:
    try:
        decoder = zlib.decompressobj(-15)
        output = decoder.decompress(data, limit + 1)
        if len(output) > limit or decoder.unconsumed_tail:
            return None
        output += decoder.flush(limit + 1 - len(output))
        if len(output) > limit or not decoder.eof or decoder.unused_data:
            return None
        return output
    except zlib.error:
        return None


def _read_descriptor(
    data: bytes, body_start: int, method: int, *, scan_budget: int = MAX_STORED_DESCRIPTOR_SCAN
) -> tuple[tuple[bytes, int] | None, int]:
    """Recover a local entry whose sizes/CRC are in a trailing data descriptor."""
    remaining = memoryview(data)[body_start:]
    if method == zipfile.ZIP_DEFLATED:
        try:
            decoder = zlib.decompressobj(-15)
            content = decoder.decompress(remaining, MAX_ENTRY + 1)
            if len(content) > MAX_ENTRY or decoder.unconsumed_tail or not decoder.eof:
                return None, 0
            consumed = len(remaining) - len(decoder.unused_data)
            descriptor_at = body_start + consumed
            descriptor = data[descriptor_at:descriptor_at + 16]
            if descriptor.startswith(b"PK\x07\x08") and len(descriptor) >= 16:
                _sig, crc, csize, usize = struct.unpack_from("<4sIII", descriptor)
                end = descriptor_at + 16
            elif len(descriptor) >= 12:
                crc, csize, usize = struct.unpack_from("<III", descriptor)
                end = descriptor_at + 12
            else:
                return None, 0
            if csize == consumed and usize == len(content) and zlib.crc32(content) & 0xFFFFFFFF == crc:
                return (content, end), 0
        except zlib.error:
            return None, 0
        return None, 0
    if method == zipfile.ZIP_STORED:
        # Stored data has no end marker. Search only a fixed, archive-wide
        # budget and accept a candidate descriptor only when sizes and CRC fit.
        max_content = min(MAX_ENTRY, max(0, len(data) - body_start - 12), max(0, scan_budget))
        def candidate(descriptor_at: int, *, signed: bool = False) -> tuple[bytes, int] | None:
            descriptor_size = 16 if signed else 12
            content_size = descriptor_at - body_start
            if content_size < 0 or content_size > max_content or descriptor_at + descriptor_size > len(data):
                return None
            if signed:
                signature, crc, compressed_size, uncompressed_size = struct.unpack_from("<4sIII", data, descriptor_at)
                if signature != b"PK\x07\x08":
                    return None
            else:
                crc, compressed_size, uncompressed_size = struct.unpack_from("<III", data, descriptor_at)
            if compressed_size != uncompressed_size or compressed_size != content_size:
                return None
            content = data[body_start:descriptor_at]
            if zlib.crc32(content) & 0xFFFFFFFF != crc:
                return None
            return content, descriptor_at + descriptor_size

        # Most truncated archives end at the descriptor or retain the next
        # local/central header. Test these likely boundaries before byte scan.
        eof_candidate = candidate(len(data) - 12)
        if eof_candidate is not None:
            return eof_candidate, len(data) - 12 - body_start

        search_stop = min(len(data), body_start + max_content + 13)
        signatures = (
            (b"PK\x07\x08", 0, True),
            (b"PK\x03\x04", 12, False),
            (b"PK\x01\x02", 12, False),
            (b"PK\x05\x06", 12, False),
        )
        candidate_checks = 0
        for marker_bytes, backtrack, signed in signatures:
            marker = data.find(marker_bytes, body_start, search_stop)
            while marker >= 0 and candidate_checks < 64:
                candidate_checks += 1
                found = candidate(marker - backtrack, signed=signed)
                if found is not None:
                    return found, marker - backtrack - body_start
                marker = data.find(marker_bytes, marker + 1, search_stop)

        # ZIP permits an unsigned 12-byte descriptor. For stored entries the
        # descriptor's self-consistent size and CRC is the fallback delimiter.
        last = min(len(data) - 12, body_start + max_content)
        for descriptor_at in range(body_start, last + 1):
            content_size = descriptor_at - body_start
            crc, compressed_size, uncompressed_size = struct.unpack_from("<III", data, descriptor_at)
            if compressed_size == uncompressed_size == content_size:
                content = data[body_start:descriptor_at]
                if zlib.crc32(content) & 0xFFFFFFFF == crc:
                    return (content, descriptor_at + 12), content_size
        return None, max_content
    return None, 0


def _central_recovery(data: bytes, warnings: list[str], known_names: set[str] | None = None) -> list[dict]:
    """Use central-directory CRC/sizes to recover data even if local headers are damaged."""
    known_names = known_names or set()
    search_from = max(0, len(data) - (65535 + EOCD.size))
    eocd_at = data.rfind(b"PK\x05\x06", search_from)
    eocd = None
    while eocd_at >= 0:
        if eocd_at + EOCD.size <= len(data):
            candidate = EOCD.unpack_from(data, eocd_at)
            if eocd_at + EOCD.size + candidate[-1] == len(data):
                eocd = candidate
                break
        eocd_at = data.rfind(b"PK\x05\x06", search_from, eocd_at)
    if eocd is None:
        return []
    _, disk, cd_disk, disk_count, total_count, cd_size, cd_offset, _comment = eocd
    if disk or cd_disk or disk_count != total_count or total_count in (0xFFFF,) or cd_size == 0xFFFFFFFF or cd_offset == 0xFFFFFFFF:
        return []
    if total_count > MAX_ENTRIES or cd_offset + cd_size > eocd_at:
        return []
    output = []
    cursor = cd_offset
    limit = cd_offset + cd_size
    total_out = 0
    for central_index in range(min(total_count, MAX_ENTRIES)):
        if cursor + CENTRAL.size > limit or data[cursor:cursor + 4] != b"PK\x01\x02":
            found = data.find(b"PK\x01\x02", cursor + 1, limit)
            if found < 0 or found + CENTRAL.size > limit:
                warnings.append(f"Central directory record {central_index} is damaged; remaining entries were not located")
                break
            warnings.append(f"Skipped damaged central-directory bytes [{cursor},{found})")
            cursor = found
        fields = CENTRAL.unpack_from(data, cursor)
        (signature, _made, _needed, flags, method, _mtime, _mdate, crc, compressed_size, file_size,
         name_len, extra_len, comment_len, disk_start, _internal, external, local_offset) = fields
        record_end = cursor + CENTRAL.size + name_len + extra_len + comment_len
        if signature != b"PK\x01\x02" or record_end > limit or disk_start != 0 or not name_len:
            warnings.append(f"Central directory metadata at offset {cursor} is invalid")
            break
        raw_name = data[cursor + CENTRAL.size:cursor + CENTRAL.size + name_len]
        try:
            name = raw_name.decode("utf-8" if flags & 0x0800 else "cp437")
        except UnicodeDecodeError:
            name = raw_name.decode("cp437", errors="replace")
        cursor = record_end
        if name in known_names or name.endswith("/"):
            continue
        mode = (external >> 16) & 0xFFFF
        if stat.S_ISLNK(mode) or flags & 1 or method not in SUPPORTED_METHODS:
            continue
        if compressed_size > MAX_ENTRY or file_size > MAX_ENTRY or file_size + total_out > MAX_TOTAL:
            warnings.append(f"Central entry skipped by size limit: {name}")
            continue
        if file_size and (compressed_size == 0 or file_size / max(compressed_size, 1) > 1000):
            warnings.append(f"Central entry skipped by expansion-ratio limit: {name}")
            continue
        if local_offset + LOCAL.size > len(data):
            warnings.append(f"Central entry local offset is outside archive: {name}")
            continue
        try:
            local = LOCAL.unpack_from(data, local_offset)
        except struct.error:
            continue
        local_name_len, local_extra_len = local[-2:]
        starts = []
        if local_name_len <= 65535 and local_extra_len <= 65535:
            starts.append(local_offset + LOCAL.size + local_name_len + local_extra_len)
            starts.append(local_offset + LOCAL.size + name_len + local_extra_len)
        starts.append(local_offset + LOCAL.size + name_len)
        content = None
        chosen_start = None
        for body_start in dict.fromkeys(starts):
            if body_start < local_offset + LOCAL.size or body_start + compressed_size > len(data):
                continue
            compressed = data[body_start:body_start + compressed_size]
            candidate = compressed if method == zipfile.ZIP_STORED else _inflate_raw(compressed, MAX_ENTRY)
            if candidate is not None and len(candidate) == file_size and zlib.crc32(candidate) & 0xFFFFFFFF == crc:
                content, chosen_start = candidate, body_start
                break
        if content is None:
            continue
        total_out += len(content)
        index = len(output) + 1
        output.append({
            "filename": _flat_name(name, index), "extension": Path(name.replace("\\", "/").rsplit("/", 1)[-1]).suffix.lower(),
            "data": content, "content_units": [name], "source_ranges": [], "source_bytes_verified": len(content),
            "structurally_valid": True, "readable": False,
            "evidence": {"entry_name": name, "local_header_offset": local_offset, "data_offset": chosen_start,
                        "compression_method": method, "crc32_valid": True, "recovery_source": "central directory metadata; local header may be damaged"},
            "note": "Entry content verified against central-directory size and CRC; no source path was used for output.",
        })
    return output


def _orphan_central_recovery(data: bytes, warnings: list[str], known_names: set[str] | None = None) -> list[dict]:
    """Recover CRC-verified entries from central records when EOCD is missing."""
    known_names = set(known_names or ())
    output = []
    search_from = 0
    runs = 0
    compressed_budget = MAX_ARCHIVE
    while runs < MAX_ORPHAN_CENTRAL_RUNS:
        start = data.find(b"PK\x01\x02", search_from)
        if start < 0:
            break
        cursor = start
        count = 0
        run_compressed = 0
        while count < MAX_ENTRIES and cursor + CENTRAL.size <= len(data) and data[cursor:cursor + 4] == b"PK\x01\x02":
            try:
                fields = CENTRAL.unpack_from(data, cursor)
            except struct.error:
                break
            (_signature, _made, _needed, _flags, _method, _mtime, _mdate, _crc, compressed_size, _file_size,
             name_len, extra_len, comment_len, _disk_start, _internal, _external, local_offset) = fields
            record_end = cursor + CENTRAL.size + name_len + extra_len + comment_len
            # Central records must be bounded and refer to a local header before
            # their own record; this rejects most signature-shaped payload bytes.
            if not name_len or record_end > len(data) or local_offset + LOCAL.size > cursor:
                break
            run_compressed += min(compressed_size, MAX_ENTRY)
            cursor = record_end
            count += 1
        if count == 0:
            search_from = start + 4
            continue
        if run_compressed > compressed_budget:
            warnings.append("Orphan central-directory recovery reached its compressed-data budget")
            break
        compressed_budget -= run_compressed
        runs += 1
        # Add a synthetic EOCD only in memory so the existing bounded central
        # parser can validate this contiguous record run and each entry's CRC.
        synthetic_eocd = EOCD.pack(b"PK\x05\x06", 0, 0, count, count, cursor - start, start, 0)
        synthetic = data[:cursor] + synthetic_eocd
        recovered = _central_recovery(synthetic, warnings, known_names)
        for item in recovered:
            name = item["evidence"]["entry_name"]
            if name in known_names:
                continue
            item["evidence"]["recovery_source"] = "orphan central-directory record; EOCD unavailable"
            item["note"] = "Entry content passed central-directory size and CRC checks; the missing EOCD and archive structure were not reconstructed."
            output.append(item)
            known_names.add(name)
        search_from = cursor
    if runs >= MAX_ORPHAN_CENTRAL_RUNS and data.find(b"PK\x01\x02", search_from) >= 0:
        warnings.append("Orphan central-directory recovery stopped at its run limit")
    return output


def external_validate(path: Path, *, timeout: float = 5.0) -> dict:
    """Use the Windows tar/libarchive reader to independently list ZIP members."""
    executable = shutil.which("tar")
    if not executable:
        return {"available": False, "valid": None, "validator": None, "note": "tar/libarchive is not installed"}
    try:
        result = subprocess.run([executable, "-tf", str(path)], capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": True, "valid": False, "validator": "tar/libarchive", "note": type(exc).__name__}
    return {"available": True, "valid": result.returncode == 0, "validator": "tar/libarchive", "returncode": result.returncode,
            "listed_entries": len([line for line in result.stdout.splitlines() if line]), "stderr": result.stderr[:500]}


def _preflight_directory(data: bytes) -> tuple[int | None, str | None]:
    """Bound central-directory metadata before ZipFile materializes ZipInfo objects."""
    start = max(0, len(data) - (65535 + EOCD.size))
    pos = data.rfind(b"PK\x05\x06", start)
    fields = None
    while pos >= 0:
        if pos + EOCD.size <= len(data):
            candidate = EOCD.unpack_from(data, pos)
            if pos + EOCD.size + candidate[-1] == len(data):
                fields = candidate
                break
        pos = data.rfind(b"PK\x05\x06", start, pos)
    if fields is None:
        return None, "End-of-central-directory record not found or malformed"
    signature, disk, directory_disk, disk_count, total_count, directory_size, directory_offset, comment_size = fields
    if disk or directory_disk or disk_count != total_count:
        return None, "Multi-disk ZIP is unsupported"
    if total_count == 0xFFFF or directory_size == 0xFFFFFFFF or directory_offset == 0xFFFFFFFF:
        return None, "ZIP64 metadata is not supported by the bounded recovery path"
    if total_count > MAX_ENTRIES:
        return total_count, "Central directory exceeds the 5,000-entry limit"
    if directory_offset + directory_size > pos:
        return None, "Central directory bounds exceed the archive"
    return total_count, None


def _local_recovery(data: bytes, warnings: list[str], *, stored_only: bool = False) -> list[dict]:
    artifacts = []
    offset = 0
    index = 0
    total_out = 0
    descriptor_scan_budget = MAX_STORED_DESCRIPTOR_SCAN
    payload_budget = MAX_ARCHIVE
    header_attempts = 0
    while offset + LOCAL.size <= len(data) and len(artifacts) < MAX_ENTRIES:
        if struct.unpack_from("<I", data, offset)[0] != LOCAL_SIGNATURE:
            found = data.find(b"PK\x03\x04", offset + 1)
            if found < 0:
                break
            offset = found
            continue
        try:
            signature, _version, flags, method, _time, _date, crc, compressed_size, uncompressed_size, name_len, extra_len = LOCAL.unpack_from(data, offset)
        except struct.error:
            break
        start = offset + LOCAL.size
        header_attempts += 1
        if header_attempts > MAX_ENTRIES:
            warnings.append("Local-header scan reached its attempt limit")
            break
        name_end, body_start = start + name_len, start + name_len + extra_len
        data_end = body_start + compressed_size
        safe_header = (
            signature == LOCAL_SIGNATURE and name_len > 0 and name_end <= len(data) and body_start <= len(data)
            and (not stored_only or (method == zipfile.ZIP_STORED and not flags & 8))
            and not flags & 0x0001 and method in SUPPORTED_METHODS
            and (bool(flags & 0x0008) or (compressed_size <= MAX_ENTRY and uncompressed_size <= MAX_ENTRY and data_end <= len(data)))
        )
        if not safe_header:
            warnings.append(f"Skipped local header at offset {offset}: unsafe flags, sizes, or unsupported compression")
            offset += 4
            continue
        name_raw = data[start:name_end]
        try:
            name = name_raw.decode("utf-8" if flags & 0x0800 else "cp437")
        except UnicodeDecodeError:
            warnings.append(f"Skipped undecodable local filename at offset {offset}")
            offset = data_end
            continue
        if flags & 0x0008:
            descriptor, scanned = _read_descriptor(data, body_start, method, scan_budget=descriptor_scan_budget)
            descriptor_scan_budget = max(0, descriptor_scan_budget - scanned)
            if descriptor is None:
                warnings.append(f"Entry at local-header offset {offset} has an unreadable data descriptor")
                following = data.find(b"PK\x03\x04", body_start + 1)
                if following < 0:
                    break
                offset = following
                continue
            content, data_end = descriptor
            crc_ok = True  # Descriptor size and CRC were checked inside _read_descriptor.
        else:
            if compressed_size > payload_budget:
                warnings.append("Local-header scan reached its payload budget")
                break
            payload_budget -= compressed_size
            if uncompressed_size > 1000 * max(compressed_size, 1):
                offset += 4
                continue
            compressed = data[body_start:data_end]
            content = compressed if method == zipfile.ZIP_STORED else _inflate_raw(compressed, uncompressed_size)
            crc_ok = content is not None and len(content) == uncompressed_size and zlib.crc32(content) & 0xFFFFFFFF == crc
        if crc_ok:
            index += 1
            total_out += len(content)
            if total_out > MAX_TOTAL:
                warnings.append("Local-header extraction reached the 64 MiB aggregate limit")
                break
            artifacts.append({
                "filename": _flat_name(name, index), "extension": Path(name).suffix.lower(), "data": content,
                "content_units": [name], "source_ranges": [], "source_bytes_verified": len(content),
                "structurally_valid": True, "readable": False,
                "evidence": {"entry_name": name, "local_header_offset": offset, "compression_method": method, "crc32_valid": True, "recovery_source": "local header"},
                "note": "Entry content recovered from a complete local header and verified against its CRC-32.",
            })
            offset = data_end
        else:
            warnings.append(f"Entry at local-header offset {offset} failed size/decompression/CRC verification")
            offset += 4
    return artifacts


def _portable_member_path(name: str) -> bool:
    path = name.replace("\\", "/").removesuffix("/")
    return all(part and part not in (".", "..") and "\x00" not in part and ":" not in part
               for part in path.split("/"))


def recover(path: Path) -> dict:
    size = path.stat().st_size
    evidence = {"archive_size_bytes": size, "entries": [], "warnings": []}
    if size > MAX_ARCHIVE:
        return {"artifacts": [], "evidence": evidence, "note": "ZIP exceeds the 64 MiB archive limit."}
    data = path.read_bytes()
    artifacts = []
    total_uncompressed = 0
    declared_count, preflight_error = _preflight_directory(data)
    if preflight_error and any(term in preflight_error for term in ("5,000-entry limit", "ZIP64", "Multi-disk")):
        evidence["warnings"].append(preflight_error)
        return {"artifacts": [], "evidence": evidence, "note": preflight_error}
    if preflight_error:
        evidence["warnings"].append(preflight_error)
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ENTRIES:
                return {"artifacts": [], "evidence": evidence, "note": "ZIP exceeds the 5,000-entry limit."}
            if declared_count is not None and len(infos) != declared_count:
                evidence["warnings"].append("Central directory entry count mismatch")
                items = _local_recovery(data, evidence["warnings"], stored_only=True)
                return {"artifacts": items, "evidence": evidence,
                        "note": "Directory incomplete. Scanned bounded local headers for stored entries with matching size and CRC."}
            for index, info in enumerate(infos, 1):
                evidence["entries"].append({"name": info.filename, "compressed_size": info.compress_size, "size": info.file_size, "crc32": f"{info.CRC:08x}"})
                if info.is_dir():
                    continue
                mode = (info.external_attr >> 16) & 0xFFFF
                if stat.S_ISLNK(mode):
                    evidence["warnings"].append(f"Skipped symlink entry: {info.filename}")
                    continue
                if info.flag_bits & 0x1 or info.compress_type not in SUPPORTED_METHODS:
                    evidence["warnings"].append(f"Skipped encrypted or unsupported entry: {info.filename}")
                    continue
                if info.file_size > MAX_ENTRY or info.file_size + total_uncompressed > MAX_TOTAL:
                    evidence["warnings"].append(f"Skipped oversized entry: {info.filename}")
                    continue
                if info.file_size and (info.compress_size == 0 or info.file_size / max(info.compress_size, 1) > 1000):
                    evidence["warnings"].append(f"Skipped entry with excessive compression ratio: {info.filename}")
                    continue
                content = bytearray()
                try:
                    with archive.open(info, "r") as stream:
                        while True:
                            chunk = stream.read(64 * 1024)
                            if not chunk:
                                break
                            content.extend(chunk)
                            if len(content) > MAX_ENTRY or len(content) + total_uncompressed > MAX_TOTAL:
                                raise ValueError("entry exceeded decompression cap")
                except (zipfile.BadZipFile, RuntimeError, ValueError, OSError) as exc:
                    evidence["warnings"].append(f"Entry failed CRC/decompression: {info.filename} ({type(exc).__name__})")
                    continue
                if len(content) != info.file_size or zlib.crc32(content) & 0xFFFFFFFF != info.CRC:
                    evidence["warnings"].append(f"Entry failed declared size or CRC check: {info.filename}")
                    continue
                total_uncompressed += len(content)
                flat = _flat_name(info.filename, index)
                artifacts.append({
                    "filename": flat, "extension": Path(info.filename.replace("\\", "/").rsplit("/", 1)[-1]).suffix.lower(), "data": bytes(content),
                    "content_units": [info.filename], "source_ranges": [], "source_bytes_verified": len(content),
                    "structurally_valid": True, "readable": False,
                    "evidence": {"entry_name": info.filename, "header_offset": info.header_offset, "compression_method": info.compress_type, "crc32_valid": True, "recovery_source": "central directory + full stream read"},
                    "note": "Entry extracted to a flattened safe name after size limits and CRC-32 validation.",
                })
            non_dirs = [info for info in infos if not info.is_dir()]
            verified_names = {item["evidence"]["entry_name"] for item in artifacts}
            central_items = _central_recovery(data, evidence["warnings"], verified_names)
            artifacts.extend(central_items)
            verified_names.update(item["evidence"]["entry_name"] for item in central_items)
            if not evidence["warnings"] and len(verified_names) == len(non_dirs):
                artifacts.append({
                    "filename": path.stem + "-verified-copy.zip", "extension": ".zip", "data": data,
                    "content_units": [info.filename for info in non_dirs], "source_ranges": [[0, len(data)]],
                    "source_bytes_verified": len(data), "structurally_valid": True,
                    "readable": bool(non_dirs),
                    "evidence": {"all_entry_crcs_valid": True, "entry_count": len(infos),
                                 "portable_member_paths": all(_portable_member_path(info.orig_filename) for info in infos),
                                 "archive_crc_validation": "all non-directory entries read through zipfile and CRC checked"},
                    "note": "All non-directory entries were read within limits and passed size/CRC checks; the source archive was copied intact.",
                })
            return {"artifacts": artifacts, "evidence": evidence, "note": f"Validated and extracted {len(artifacts)} ZIP entries; no archive path was used as an output path."}
    except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
        evidence["warnings"].append(f"Central directory unavailable: {type(exc).__name__}; attempting bounded local-header recovery")

    central_items = _central_recovery(data, evidence["warnings"])
    if not central_items:
        central_items = _orphan_central_recovery(data, evidence["warnings"])
    local_items = _local_recovery(data, evidence["warnings"])
    recovered_names = {item["evidence"]["entry_name"] for item in central_items}
    central_items.extend(item for item in local_items if item["evidence"]["entry_name"] not in recovered_names)
    return {"artifacts": central_items, "evidence": evidence, "note": f"Recovered {len(central_items)} CRC-verified entries from available central or local metadata."}
