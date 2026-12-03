"""Controlled Python model of Nurgle's overwrite algorithm.

This models independent uniform position and replacement-byte draws. Python and
the C++ standard library do not share an identical seeded random stream, so it
does not reproduce the upstream program bit for bit.
"""

from __future__ import annotations

import math
import random


def simulate_overwrite(data: bytes, density: float, mode: int, seed: int) -> dict:
    if not math.isfinite(density) or density < 0:
        raise ValueError("density must be finite and non-negative")
    output = bytearray(data)
    size = len(output)
    rng = random.Random(seed)
    selected: set[int] = set()
    writes = 0
    if size and density > 0:
        if mode == 1 and size > 64:
            for offset in range(64):
                output[offset] = rng.randrange(256)
                selected.add(offset)
                writes += 1
        for _ in range(int(size * density)):
            offset = rng.randrange(size)
            output[offset] = rng.randrange(256)
            selected.add(offset)
            writes += 1
    changed = sum(a != b for a, b in zip(data, output))
    return {
        "data": bytes(output),
        "random_writes": writes,
        "unique_selected_positions": len(selected),
        "effectively_modified_bytes": changed,
        "bytes_preserved": size - changed,
        "input_size": size,
        "seed": seed,
    }
