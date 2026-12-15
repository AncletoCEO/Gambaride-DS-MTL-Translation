"""Ganbaride ``.spr3d`` sprite-sheet tables (UV rectangles for UI atlases)."""

from __future__ import annotations

import struct
from dataclasses import dataclass

MAGIC = b"spr\x00"
HEADER_SIZE = 24
QUAD_SIZE = 20


@dataclass(frozen=True)
class SpriteQuad:
    flags_a: int
    flags_b: int
    x: int
    y: int
    w: int
    h: int
    u: int
    v: int
    tw: int
    th: int

    @property
    def rect(self) -> tuple[int, int, int, int]:
        """Source rectangle ``(u, v, width, height)`` in the paired texture."""
        return (self.u, self.v, abs(self.w), abs(self.h))


def parse_spr3d(data: bytes | bytearray) -> list[list[SpriteQuad]]:
    """Parse a ``.spr3d`` member into its list of sprite records."""
    if len(data) < HEADER_SIZE or bytes(data[:4]) != MAGIC:
        raise ValueError("not a spr3d file")
    count = struct.unpack_from("<I", data, 12)[0]
    table_offset = struct.unpack_from("<I", data, 16)[0]
    offsets = struct.unpack_from(f"<{count}I", data, table_offset)
    records: list[list[SpriteQuad]] = []
    for record_offset in offsets:
        if record_offset + 8 > len(data):
            continue
        quad_count, data_offset = struct.unpack_from("<II", data, record_offset)
        quads: list[SpriteQuad] = []
        for index in range(quad_count):
            start = data_offset + index * QUAD_SIZE
            if start + QUAD_SIZE > len(data):
                break
            fields = struct.unpack_from("<HHhhhhHHHH", data, start)
            quads.append(SpriteQuad(*fields))
        records.append(quads)
    return records


def unique_rects(records: list[list[SpriteQuad]]) -> list[tuple[int, int, int, int]]:
    """Return unique source rectangles sorted by row and column."""
    rectangles = {quad.rect for record in records for quad in record}
    return sorted(rectangles, key=lambda rect: (rect[1], rect[0], rect[2], rect[3]))
