"""Font table/atlas patches for Ganbaride (space glyph, lowercase glyphs)."""

from __future__ import annotations

from .font import (
    TABLE_OFFSET,
    COLUMNS,
    GLYPH_WIDTH,
    GLYPH_HEIGHT,
    GameFont,
    _decode_table,
)
from .paz.add import read_member
from .paz.ganbaride import iter_paz_archives
from .rom import Rom
from .tex import fill_rect, parse, replace_pixels, set_index

SPACE_CODE = "\u3000"
SPACE_SJIS = SPACE_CODE.encode("shift_jis")
SACRIFICE_CHAR = "乙"
LOWERCASE_START = 0xFF41  # full-width ａ
LOWERCASE_COUNT = 26


def _glyph_bitmap(char: str) -> list[list[int]]:
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default()
    image = Image.new("L", (16, 16), 0)
    ImageDraw.Draw(image).text((0, 0), char, fill=255, font=font)
    bbox = image.getbbox()
    if bbox is None:
        return [[0] * GLYPH_WIDTH for _ in range(GLYPH_HEIGHT)]
    crop = image.crop(bbox)
    scale = min(10 / crop.height, 6 / crop.width)
    width = max(1, round(crop.width * scale))
    height = max(1, round(crop.height * scale))
    glyph = crop.resize((width, height), Image.NEAREST)

    bitmap = [[0] * GLYPH_WIDTH for _ in range(GLYPH_HEIGHT)]
    top = GLYPH_HEIGHT - height
    for y in range(height):
        for x in range(width):
            if glyph.getpixel((x, y)) > 64:
                for dx in (0, 1):
                    if x + dx < GLYPH_WIDTH - 1:
                        bitmap[top + y][1 + x + dx] = 1
    return bitmap


def _table_offsets(data: bytes) -> list[int]:
    table = data[TABLE_OFFSET:]
    offsets: list[int] = []
    position = 0
    while position < len(table) and len(offsets) < COLUMNS * 16:
        for size in (2, 1):
            if position + size > len(table):
                continue
            try:
                decoded = table[position : position + size].decode("shift_jis")
            except UnicodeDecodeError:
                continue
            if len(decoded) == 1 and decoded != "\x00":
                offsets.append(TABLE_OFFSET + position)
                position += size
                break
        else:
            position += 1
    return offsets


def _write_glyph(pixels: bytearray, texture, index: int, bitmap: list[list[int]]) -> None:
    column = index % COLUMNS
    row = index // COLUMNS
    left = column * GLYPH_WIDTH
    top = row * GLYPH_HEIGHT
    for y in range(GLYPH_HEIGHT):
        for x in range(GLYPH_WIDTH):
            set_index(pixels, texture, left + x, top + y, 1 if bitmap[y][x] else 0)


def patch_font_members(table_data: bytes, atlas_data: bytes) -> tuple[bytes, bytes]:
    chars = list(_decode_table(table_data))
    offsets = _table_offsets(table_data)
    new_table = bytearray(table_data)
    texture = parse(atlas_data)
    pixels = bytearray(texture.pixels)

    def replace_slot(old_char: str, new_char: str, bitmap: list[list[int]] | None) -> None:
        index = chars.index(old_char)
        position = offsets[index]
        encoded = new_char.encode("shift_jis")
        if len(encoded) != 2:
            raise ValueError(f"{new_char!r} is not a two-byte code")
        new_table[position : position + 2] = encoded
        if bitmap is None:
            column = index % COLUMNS
            row = index // COLUMNS
            fill_rect(
                pixels,
                texture,
                column * GLYPH_WIDTH,
                row * GLYPH_HEIGHT,
                GLYPH_WIDTH,
                GLYPH_HEIGHT,
                0,
            )
        else:
            _write_glyph(pixels, texture, index, bitmap)

    if SPACE_CODE not in chars:
        replace_slot(SACRIFICE_CHAR, SPACE_CODE, None)
        chars[chars.index(SACRIFICE_CHAR)] = SPACE_CODE

    if chr(LOWERCASE_START) not in chars:
        kanji_indices = [
            index for index, char in enumerate(chars) if 0x4E00 <= ord(char) <= 0x9FFF
        ]
        slots = kanji_indices[-LOWERCASE_COUNT:]
        for offset, index in enumerate(slots):
            old_char = chars[index]
            new_char = chr(LOWERCASE_START + offset)
            replace_slot(old_char, new_char, _glyph_bitmap(chr(ord("a") + offset)))
            chars[index] = new_char

    return bytes(new_table), replace_pixels(atlas_data, bytes(pixels))


def build_font_patches(rom: Rom) -> list[dict[str, object]]:
    patches: list[dict[str, object]] = []
    for rom_file, add_data, members in iter_paz_archives(rom):
        if "adv_font.bin" not in members or "adv_font.tex" not in members:
            continue
        table_data = read_member(add_data, "adv_font.bin")
        atlas_data = read_member(add_data, "adv_font.tex")
        chars = _decode_table(table_data)
        if SPACE_CODE in chars and chr(LOWERCASE_START) in chars:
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
