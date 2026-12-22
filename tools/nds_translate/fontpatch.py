"""Font table/atlas patches for Ganbaride (space glyph, lowercase glyphs)."""

from __future__ import annotations

from .font import (
    TABLE_OFFSET,
    COLUMNS,
    GLYPH_WIDTH,
    GLYPH_HEIGHT,
    GameFont,
    _decode_table,
    _row_offsets,
)
from .lowercase_glyphs import glyph_bitmap as lowercase_glyph_bitmap
from .paz.add import read_member
from .paz.ganbaride import iter_paz_archives
from .rom import Rom
from .tex import fill_rect, parse, replace_pixels, set_index
from .textfmt import to_fullwidth

SPACE_CODE = "\u3000"
SPACE_SJIS = SPACE_CODE.encode("shift_jis")
SACRIFICE_CHAR = "乙"
LOWERCASE_START = 0xFF41  # full-width ａ
LOWERCASE_COUNT = 26

# Kanji that appear in non-ADT raw strings (manifest format == "raw") and must
# not be recycled as decorative glyph slots.
PROTECTED_KANJI: frozenset[str] = frozenset("仮入力号思戦手新王蛇負電面響騎鬼龍")

EXTRA_GLYPHS: tuple[tuple[str, str], ...] = (
    ("\u2019", "'"),
    ("\uff1a", ":"),
    ("\uff1b", ";"),
    ("\uff05", "%"),
    ("\uff20", "@"),
    ("\uff03", "#"),
    ("\uff1d", "="),
    ("\u301c", "~"),
)


def _shade(mask: list[list[bool]]) -> list[list[int]]:
    on = {
        (x, y)
        for y in range(GLYPH_HEIGHT)
        for x in range(GLYPH_WIDTH)
        if mask[y][x]
    }
    boundary = set()
    for x, y in on:
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if not (0 <= nx < GLYPH_WIDTH and 0 <= ny < GLYPH_HEIGHT) or not mask[ny][nx]:
                    boundary.add((x, y))
                    break
            else:
                continue
            break
    bitmap = [[0] * GLYPH_WIDTH for _ in range(GLYPH_HEIGHT)]
    for x, y in on:
        bitmap[y][x] = 1 if (x, y) in boundary else 15
    return bitmap


def _outline_fill(mask: list[list[bool]]) -> list[list[int]]:
    bitmap = [[0] * GLYPH_WIDTH for _ in range(GLYPH_HEIGHT)]
    for y in range(GLYPH_HEIGHT):
        for x in range(GLYPH_WIDTH):
            if mask[y][x]:
                bitmap[y][x] = 15
    for y in range(GLYPH_HEIGHT):
        for x in range(GLYPH_WIDTH):
            if mask[y][x]:
                continue
            if any(
                0 <= x + dx < GLYPH_WIDTH
                and 0 <= y + dy < GLYPH_HEIGHT
                and mask[y + dy][x + dx]
                for dy in (-1, 0, 1)
                for dx in (-1, 0, 1)
                if dx or dy
            ):
                bitmap[y][x] = 1
    return bitmap


def _glyph_bitmap(char: str, nitro=None) -> list[list[int]]:
    return lowercase_glyph_bitmap(char)


def _punctuation_bitmap(char: str) -> list[list[int]]:
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default(size=16)
    bbox = font.getbbox(char, stroke_width=1, anchor="ms")
    if bbox[2] - bbox[0] > GLYPH_WIDTH - 2:
        for size in range(16, 8, -1):
            font = ImageFont.load_default(size=size)
            bbox = font.getbbox(char, stroke_width=1, anchor="ms")
            if bbox[2] - bbox[0] <= GLYPH_WIDTH - 2:
                break
    image = Image.new("L", (16, 16), 0)
    ImageDraw.Draw(image).text(
        (GLYPH_WIDTH // 2, 14),
        char,
        font=font,
        fill=255,
        anchor="ms",
        stroke_width=1,
        stroke_fill=255,
    )
    mask = [
        [image.getpixel((x, y)) >= 80 for x in range(GLYPH_WIDTH)]
        for y in range(GLYPH_HEIGHT)
    ]
    return _shade(mask)


def _table_offsets(data: bytes) -> list[int]:
    offsets = _row_offsets(data)
    if offsets:
        return [row_start + column * 2 for row_start in offsets for column in range(COLUMNS)]
    table = data[TABLE_OFFSET:]
    result: list[int] = []
    position = 0
    while position < len(table) and len(result) < COLUMNS * 16:
        for size in (2, 1):
            if position + size > len(table):
                continue
            try:
                decoded = table[position : position + size].decode("shift_jis")
            except UnicodeDecodeError:
                continue
            if len(decoded) == 1 and decoded != "\x00":
                result.append(TABLE_OFFSET + position)
                position += size
                break
        else:
            position += 1
    return result


def _pixel_index(pixels, texture, x: int, y: int) -> int:
    position = y * texture.width + x
    if texture.bpp == 4:
        byte = pixels[position >> 1]
        return byte >> 4 if position & 1 else byte & 0x0F
    if texture.bpp == 8:
        return pixels[position]
    raise ValueError(f"unsupported font bpp {texture.bpp}")


def _copy_glyph_cell(pixels, texture, source_index: int, dest_index: int) -> None:
    scol, srow = source_index % COLUMNS, source_index // COLUMNS
    dcol, drow = dest_index % COLUMNS, dest_index // COLUMNS
    for y in range(GLYPH_HEIGHT):
        for x in range(GLYPH_WIDTH):
            set_index(
                pixels,
                texture,
                dcol * GLYPH_WIDTH + x,
                drow * GLYPH_HEIGHT + y,
                _pixel_index(
                    pixels,
                    texture,
                    scol * GLYPH_WIDTH + x,
                    srow * GLYPH_HEIGHT + y,
                ),
            )


def _write_glyph(pixels: bytearray, texture, index: int, bitmap: list[list[int]]) -> None:
    column = index % COLUMNS
    row = index // COLUMNS
    left = column * GLYPH_WIDTH
    top = row * GLYPH_HEIGHT
    for y in range(GLYPH_HEIGHT):
        for x in range(GLYPH_WIDTH):
            set_index(pixels, texture, left + x, top + y, bitmap[y][x])


def patch_font_members(
    table_data: bytes, atlas_data: bytes, nitro=None
) -> tuple[bytes, bytes]:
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

    kanji_indices = [
        index
        for index, char in enumerate(chars)
        if 0x4E00 <= ord(char) <= 0x9FFF and char not in PROTECTED_KANJI
    ]
    if any(char not in chars for char, _shape in EXTRA_GLYPHS):
        extra_slots = kanji_indices[
            -LOWERCASE_COUNT - len(EXTRA_GLYPHS) : -LOWERCASE_COUNT
        ]
        for (new_char, shape), index in zip(EXTRA_GLYPHS, extra_slots):
            if new_char in chars:
                continue
            old_char = chars[index]
            replace_slot(old_char, new_char, _punctuation_bitmap(shape))
            chars[index] = new_char

    if chr(LOWERCASE_START) not in chars:
        slots = kanji_indices[-LOWERCASE_COUNT:]
        for offset, index in enumerate(slots):
            old_char = chars[index]
            new_char = chr(LOWERCASE_START + offset)
            replace_slot(old_char, new_char, _glyph_bitmap(chr(ord("a") + offset)))
            chars[index] = new_char

    ascii_entries: list[tuple[int, str]] = []
    for code in range(0x20, 0x7F):
        source = to_fullwidth(chr(code))
        if len(source) == 1 and source in chars:
            ascii_entries.append((code, source))
    used_slots = set(
        kanji_indices[-LOWERCASE_COUNT - len(EXTRA_GLYPHS) :]
    )
    free_slots = [index for index in kanji_indices if index not in used_slots]
    if len(free_slots) < len(ascii_entries):
        raise ValueError("not enough free kanji slots for ASCII entries")
    for slot, (code, source) in zip(free_slots, ascii_entries):
        old_char = chars[slot]
        position = offsets[slot]
        new_table[position : position + 2] = bytes((code, 0))
        _copy_glyph_cell(pixels, texture, chars.index(source), slot)
        chars[slot] = chr(code)

    return bytes(new_table), replace_pixels(atlas_data, bytes(pixels))


def build_font_patches(rom: Rom) -> list[dict[str, object]]:
    patches: list[dict[str, object]] = []
    for rom_file, add_data, members in iter_paz_archives(rom):
        if "adv_font.bin" not in members or "adv_font.tex" not in members:
            continue
        table_data = read_member(add_data, "adv_font.bin")
        atlas_data = read_member(add_data, "adv_font.tex")
        chars = _decode_table(table_data)
        required = [SPACE_CODE, chr(LOWERCASE_START)] + [char for char, _shape in EXTRA_GLYPHS]
        if all(char in chars for char in required):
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
