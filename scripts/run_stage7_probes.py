"""Run directed stage 7 probes using the package on PYTHONPATH."""

import argparse
import hashlib
import io
import json
import random
import struct
import tempfile
import time
import tracemalloc
import zipfile
import zlib
from pathlib import Path

from nurgle_recovery_lab.recovery import pdf_file, png_file, zip_file


def measure(handler, damaged, expected, **labels):
    tracemalloc.start()
    started = time.perf_counter()
    try:
        recovered = handler(damaged)
        elapsed = time.perf_counter() - started
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return dict(**labels, damaged_sha256=hashlib.sha256(damaged).hexdigest(),
                exact_units=int(recovered == expected), produced=bool(recovered),
                seconds=round(elapsed, 6), traced_peak_bytes=peak)


def png_pixels(raw):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "probe.png"
        path.write_bytes(raw)
        artifacts = png_file.recover(path)["artifacts"]
        if not artifacts:
            return b""
        chunks, _, _ = png_file._parse_chunks(artifacts[0]["data"])
        return zlib.decompress(b"".join(chunk.data for chunk in chunks if chunk.kind == b"IDAT"))


def probes():
    for seed in (12041, 13033, 17093):
        rng = random.Random(seed)
        pixels = b"\0" + rng.randbytes(24)
        header = struct.pack(">IIBBBBB", 8, 1, 8, 2, 0, 0, 0)
        compressed = zlib.compress(pixels)
        pieces = [png_file._chunk(b"IDAT", piece) for piece in (compressed[:8], compressed[8:16], compressed[16:])]
        pieces[:2] = [p[:-4] + bytes(value ^ 255 for value in p[-4:]) for p in pieces[:2]]
        image = png_file.SIGNATURE + png_file._chunk(b"IHDR", header) + b"".join(pieces) + png_file._chunk(b"IEND", b"")
        yield measure(png_pixels, image, pixels, format="PNG", unit="scanline", seed=seed)

        literal = f"Source sequence {rng.randrange(1000000)}"
        document = (b"1 0 obj\n<< /Type /Catalog >>\n2 0 obj\n<< >>\nstream\nBT (" +
                    literal.encode() + b") Tj ET\nendstream\nendobj")

        def object_text(raw):
            return [item[0] for obj in pdf_file._objects(raw)[0] if obj["number"] == 2 for item in obj["text_items"]]

        yield measure(object_text, document, [literal], format="PDF", unit="object-attributed text", seed=seed)

        member = rng.randbytes(80)
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as writer:
            # Explicit metadata keeps the damaged hash stable across invocations.
            writer.writestr(zipfile.ZipInfo("bad.bin"), b"abcd")
            writer.writestr(zipfile.ZipInfo("good.bin"), member)
        damaged = bytearray(archive.getvalue())
        struct.pack_into("<II", damaged, 18, 120, 120)

        def member_bytes(raw):
            return [a["data"] for a in zip_file._local_recovery(raw, []) if a["evidence"]["entry_name"] == "good.bin"]

        yield measure(member_bytes, bytes(damaged), [member], format="ZIP", unit="stored member", seed=seed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    results = list(probes())
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(results, stream, indent=2)
        stream.write("\n")
