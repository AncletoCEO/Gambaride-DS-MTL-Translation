"""Ganbaride ``.scr`` 32x32 tilemaps (2,080 bytes: 32-byte header + 1024 u16 entries)."""

from __future__ import annotations

import struct
from pathlib import Path

from .tex import TextureImage

TILES = 32
TILE_SIZE = 8
HEADER_SIZE = 32


def parse_entries(data: bytes) -> list[tuple[int, int, int, int]]:
    """Return ``(tile, hflip, vflip, palette_bank)`` for the 1024 entries."""
    if len(data) < HEADER_SIZE + TILES * TILES * 2:
        raise ValueError("scr file too small")
    entries = struct.unpack_from("<1024H", data, HEADER_SIZE)
    return [
        (
            entry & 0x3FF,
            (entry >> 10) & 1,
            (entry >> 11) & 1,
            (entry >> 12) & 0xF,
        )
        for entry in entries
    ]


def render_scr(data: bytes, tileset: TextureImage):
    """Render a ``.scr`` tilemap with its ``.char`` tileset to a Pillow image."""
    from PIL import Image

    entries = parse_entries(data)
    width = TILES * TILE_SIZE
    height = TILES * TILE_SIZE
    image = Image.new("RGB", (width, height))
    pixels = image.load()
    tiles_across = tileset.width // TILE_SIZE
    for index, (tile, hflip, vflip, bank) in enumerate(entries):
        tile_x = index % TILES
        tile_y = index // TILES
        base_x = (tile % tiles_across) * TILE_SIZE
        base_y = (tile // tiles_across) * TILE_SIZE
        for y in range(TILE_SIZE):
            for x in range(TILE_SIZE):
                sx = (TILE_SIZE - 1 - x) if hflip else x
                sy = (TILE_SIZE - 1 - y) if vflip else y
                value = tileset.index_at(base_x + sx, base_y + sy)
                color_index = bank * 16 + value
                color = (
                    tileset.palette[color_index]
                    if color_index < len(tileset.palette)
                    else (255, 0, 255)
                )
                pixels[tile_x * TILE_SIZE + x, tile_y * TILE_SIZE + y] = color
    return image


def save_png(scr_data: bytes, tileset: TextureImage, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    render_scr(scr_data, tileset).save(path)
    return path
