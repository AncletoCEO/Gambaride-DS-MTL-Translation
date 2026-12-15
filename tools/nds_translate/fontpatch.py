"""Font table/atlas patches for Ganbaride (blank space glyph, lowercase slots)."""

from __future__ import annotations

from .font import TABLE_OFFSET, COLUMNS, GLYPH_WIDTH, GLYPH_HEIGHT, _decode_table
from .paz.add import read_member
from .paz.ganbaride import iter_paz_archives
from .rom import Rom
from .tex import fill_rect, parse, replace_pixels

SPACE_CODE = "\u3000"
SPACE_SJIS = SPACE_CODE.encode("shift_jis")
SACRIFICE_CHAR = "乙"


def _table_offset_of(data: bytes, char: str) -> int:
    """Byte offset of ``char`` inside the character table."""
    table = data[TABLE_OFFSET:]
    position = 0
    count = 0
    while position < len(table) and count < COLUMNS * 16:
        for size in (2, 1):
            if position + size > len(table):
                continue
            try:
                decoded = table[position : position + size].decode("shift_jis")
            except UnicodeDecodeError:
                continue
            if len(decoded) == 1 and decoded != "\x00":
                if decoded == char:
                    return TABLE_OFFSET + position
                position += size
                count += 1
                break
        else:
            position += 1
    raise KeyError(char)


def _char_index(data: bytes, char: str) -> int:
    return list(_decode_table(data)).index(char)


def patch_font_members(table_data: bytes, atlas_data: bytes) -> tuple[bytes, bytes]:
    code_offset = _table_offset_of(table_data, SACRIFICE_CHAR)
    new_table = bytearray(table_data)
    if len(SPACE_SJIS) != 2:
        raise ValueError("space code must be two bytes")
    new_table[code_offset : code_offset + 2] = SPACE_SJIS

    index = _char_index(table_data, SACRIFICE_CHAR)
    texture = parse(atlas_data)
    pixels = bytearray(texture.pixels)
    column = index % COLUMNS
    row = index // COLUMNS
    fill_rect(pixels, texture, column * GLYPH_WIDTH, row * GLYPH_HEIGHT, GLYPH_WIDTH, GLYPH_HEIGHT, 0)
    new_atlas = replace_pixels(atlas_data, bytes(pixels))
    return bytes(new_table), new_atlas


def build_font_patches(rom: Rom) -> list[dict[str, object]]:
    patches: list[dict[str, object]] = []
    for rom_file, add_data, members in iter_paz_archives(rom):
        if "adv_font.bin" not in members or "adv_font.tex" not in members:
            continue
        table_data = read_member(add_data, "adv_font.bin")
        atlas_data = read_member(add_data, "adv_font.tex")
        if SPACE_SJIS in table_data:
            continue
        new_table, new_atlas = patch_font_members(table_data, atlas_data)
        for name, original, edited in (
            ("adv_font.bin", table_data, new_table),
            ("adv_font.tex", atlas_data, new_atlas),
        ):
            diff = [[index, value] for index, value in enumerate(edited) if value != original[index]]
            patches.append(
                {
                    "paz": rom_file.name,
                    "file_id": rom_file.id,
                    "member": name,
                    "bytes": diff,
                }
            )
    return patches
