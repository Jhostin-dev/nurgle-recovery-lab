"""Create deterministic synthetic reference files for the recovery lab."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import zlib
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "fixtures" / "original"


def png_chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def make_files() -> dict[str, bytes]:
    png = (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + png_chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00"))
        + png_chunk(b"IEND", b"")
    )
    pdf = (
        b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\n%%EOF\n"
    )
    binary = struct.pack("<4sHHI", b"NRLB", 1, 2, 2) + struct.pack("<I", 3) + b"abc" + struct.pack("<I", 4) + b"WXYZ"
    zip_bytes_path = OUT / "_zip_build.zip"
    with ZipFile(zip_bytes_path, "w", compression=ZIP_STORED) as archive:
        for name, content in (("note.txt", b"synthetic archive\n"), ("meta.json", b'{"fixture":true}\n')):
            info = ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_STORED
            info.create_system = 0
            archive.writestr(info, content)
    zip_data = zip_bytes_path.read_bytes()
    zip_bytes_path.unlink()
    return {
        "sample.txt": b"Synthetic forensic fixture; no user data.\nLine two.\n",
        "sample.csv": b"id,name,score\n1,Ada,10\n2,Linus,9\n",
        "sample.json": b'{"case":"synthetic","items":[1,2,3],"active":true}\n',
        "sample.png": png,
        "sample.zip": zip_data,
        "sample.pdf": pdf,
        "sample.nrlb": binary,
        "size-0.bin": b"",
        "size-63.bin": bytes((i * 17 + 3) % 256 for i in range(63)),
        "size-64.bin": bytes((i * 17 + 3) % 256 for i in range(64)),
        "size-65.bin": bytes((i * 17 + 3) % 256 for i in range(65)),
        "size-4095.bin": bytes((i * 17 + 3) % 256 for i in range(4095)),
        "size-4096.bin": bytes((i * 17 + 3) % 256 for i in range(4096)),
        "size-4097.bin": bytes((i * 17 + 3) % 256 for i in range(4097)),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="replace existing synthetic fixtures")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    files = make_files()
    existing = [name for name in files if (OUT / name).exists()]
    if existing and not args.force:
        raise SystemExit(f"Refusing to replace existing fixtures ({', '.join(existing)}); use --force deliberately.")
    manifest = {}
    for name, data in files.items():
        (OUT / name).write_bytes(data)
        manifest[name] = {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    (OUT / "SHA256SUMS.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Created {len(files)} synthetic originals in {OUT}")
    print(f"Manifest: {OUT / 'SHA256SUMS.json'}")


if __name__ == "__main__":
    main()
