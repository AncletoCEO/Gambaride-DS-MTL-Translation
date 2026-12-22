"""Story font glyphs and text rendering for Ganbaride UI work.

``adv_font.bin`` lists the 512 characters of the font in atlas order: 32
columns x 16 rows. ``adv_font.tex`` is the matching 4bpp 512x256 linear atlas
(16x16 cells, palette first, 16 shade levels/banks), matching the game's
outlined and shaded glyph style. This module exposes the glyph bitmaps so UI
textures can be redrawn with the game's own font.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import struct

from .paz.add import read_member
from .paz.ganbaride import iter_paz_archives
from .rom import Rom
from .tex import TextureImage, parse as parse_texture

COLUMNS = 32
ROWS = 16
GLYPH_WIDTH = 16
GLYPH_HEIGHT = 16
TABLE_OFFSET = 0x40


@dataclass(frozen=True)
class GameFont:
    chars: tuple[str, ...]
    atlas: TextureImage

    def glyph(self, char: str) -> list[list[int]] | None:
        try:
            index = self.chars.index(char)
        except ValueError:
            return None
        column = index % COLUMNS
        row = index // COLUMNS
        left = column * GLYPH_WIDTH
        top = row * GLYPH_HEIGHT
        return [
            [self.atlas.index_at(left + x, top + y) for x in range(GLYPH_WIDTH)]
            for y in range(GLYPH_HEIGHT)
        ]


def _row_offsets(data: bytes) -> tuple[int, ...]:
    if len(data) < 0x60:
        return ()
    offsets = tuple(struct.unpack_from("<16H", data, 0x20))
    if all(TABLE_OFFSET <= offset < len(data) for offset in offsets):
        return offsets
    return ()


def _decode_table_entry(raw: bytes) -> str | None:
    if len(raw) != 2:
        return None
    if raw[1] == 0 and raw[0] != 0:
        return chr(raw[0])
    try:
        char = raw.decode("shift_jis")
    except UnicodeDecodeError:
        return None
    if len(char) == 1 and char != "\x00":
        return char
    return None


def _decode_table(data: bytes) -> tuple[str, ...]:
    offsets = _row_offsets(data)
    if offsets:
        chars: list[str] = []
        for row_start in offsets:
            for column in range(COLUMNS):
                position = row_start + column * 2
                char = _decode_table_entry(data[position : position + 2])
                chars.append(char if char is not None else "\ufffd")
        return tuple(chars)
    table = data[TABLE_OFFSET:]
    chars = []
    position = 0
    while position < len(table) and len(chars) < COLUMNS * ROWS:
        for size in (2, 1):
            if position + size > len(table):
                continue
            try:
                char = table[position : position + size].decode("shift_jis")
            except UnicodeDecodeError:
                continue
            if len(char) == 1 and char != "\x00":
                chars.append(char)
                position += size
                break
        else:
            position += 1
    return tuple(chars)


def load_font(rom: Rom) -> GameFont:
    """Load the atlas and character table from the ROM."""
    table_data = None
    atlas_data = None
    for rom_file, add_data, members in iter_paz_archives(rom):
        if "adv_font.bin" in members and table_data is None:
            table_data = read_member(add_data, "adv_font.bin")
        if "adv_font.tex" in members and atlas_data is None:
            atlas_data = read_member(add_data, "adv_font.tex")
        if table_data is not None and atlas_data is not None:
            break
    if table_data is None or atlas_data is None:
        raise ValueError("adv_font.bin / adv_font.tex not found")
    return GameFont(chars=_decode_table(table_data), atlas=parse_texture(atlas_data))


SMALL_FONT_MEMBER = "card_font.tex"
SMALL_GLYPH = 8
SMALL_HEIGHT = 16
SMALL_COLUMNS = 32
SMALL_DIGIT_INDEX = 2 * SMALL_COLUMNS + 16
SMALL_UPPER_INDEX = 6 * SMALL_COLUMNS
SMALL_TOP_OFFSET = 2


@dataclass(frozen=True)
class SmallFont:
    atlas: TextureImage

    def glyph(self, char: str) -> list[list[int]] | None:
        if "0" <= char <= "9":
            index = SMALL_DIGIT_INDEX + ord(char) - ord("0")
        elif "A" <= char <= "Z":
            index = SMALL_UPPER_INDEX + ord(char) - ord("A")
        elif char == " ":
            return [[0] * SMALL_GLYPH for _ in range(SMALL_HEIGHT)]
        else:
            return None
        left = (index % SMALL_COLUMNS) * SMALL_GLYPH
        top = SMALL_TOP_OFFSET + (index // SMALL_COLUMNS) * SMALL_HEIGHT
        return [
            [self.atlas.index_at(left + x, top + y) & 3 for x in range(SMALL_GLYPH)]
            for y in range(SMALL_HEIGHT)
        ]


NITRO_FONT_MEMBER = "fonts.NFTR"


@dataclass(frozen=True)
class NitroFont:
    """``fonts.NFTR`` (12x16 cells, 2bpp, proportional ASCII + Japanese)."""

    glyphs: tuple[tuple[tuple[int, ...], ...], ...]
    advances: tuple[int, ...]
    mapping: dict[int, int]
    cell_width: int = 12
    cell_height: int = 16

    def glyph(self, char: str) -> list[list[int]] | None:
        index = self.mapping.get(ord(char))
        if index is None or index >= len(self.glyphs):
            return None
        return [list(row) for row in self.glyphs[index]]

    def advance(self, char: str) -> int:
        index = self.mapping.get(ord(char))
        if index is None or index >= len(self.advances):
            return self.cell_width
        return self.advances[index]

    def text_width(self, text: str) -> int:
        return sum(self.advance(char) for char in text)

    def stamp(
        self,
        pixels: bytearray,
        texture: TextureImage,
        text: str,
        x: int,
        y: int,
        color_index: int,
        *,
        shadow_index: int | None = None,
        threshold: int = 1,
    ) -> int:
        """Draw ``text`` with the game's own font; returns the advance width."""
        from .tex import set_index

        pen = x
        offset = 1 if shadow_index is not None else 0
        for char in text:
            glyph = self.glyph(char)
            advance = self.advance(char)
            if glyph is not None:
                for gy in range(self.cell_height):
                    row = glyph[gy]
                    for gx in range(self.cell_width):
                        if row[gx] < threshold:
                            continue
                        if shadow_index is not None:
                            set_index(pixels, texture, pen + gx + offset, y + gy + offset, shadow_index)
                        set_index(pixels, texture, pen + gx, y + gy, color_index)
            pen += advance
        return pen - x


def _nftr_chunks(data: bytes) -> tuple[int, int, int]:
    import struct

    fnif = struct.unpack_from("<H", data, 12)[0]
    glyphs_offset = struct.unpack_from("<I", data, fnif + 0x10)[0] - 8
    widths_offset = struct.unpack_from("<I", data, fnif + 0x14)[0] - 8
    cmap_offset = struct.unpack_from("<I", data, fnif + 0x18)[0] - 8
    return glyphs_offset, widths_offset, cmap_offset


def parse_nitro_font(data: bytes) -> NitroFont:
    import struct

    glyph_chunk, width_chunk, cmap_chunk = _nftr_chunks(data)
    content = glyph_chunk + 8
    cell_w, cell_h, tile_size, _ascent, _max_w, bpp, _rot = struct.unpack_from(
        "<BBHBBBB", data, content
    )
    tile_area = content + 8
    tile_count = (struct.unpack_from("<I", data, glyph_chunk + 4)[0] - 16) // tile_size
    glyphs: list[tuple[tuple[int, ...], ...]] = []
    for index in range(tile_count):
        raw = data[tile_area + index * tile_size : tile_area + (index + 1) * tile_size]
        bits = "".join(f"{byte:08b}" for byte in raw)
        pos = 0
        rows: list[tuple[int, ...]] = []
        for _y in range(cell_h):
            row = []
            for _x in range(cell_w):
                row.append(int(bits[pos : pos + bpp], 2))
                pos += bpp
            rows.append(tuple(row))
        glyphs.append(tuple(rows))

    advances = [cell_w] * tile_count
    position = width_chunk + 8
    while True:
        first, last = struct.unpack_from("<HH", data, position)
        next_width = struct.unpack_from("<I", data, position + 4)[0]
        entry = position + 8
        for glyph_index in range(first, last + 1):
            if glyph_index < tile_count:
                advances[glyph_index] = data[entry + (glyph_index - first) * 3 + 2]
        if not next_width:
            break
        position = next_width

    mapping: dict[int, int] = {}
    position = cmap_chunk + 8
    while True:
        first_cp, last_cp, map_type, _pad = struct.unpack_from("<HHHH", data, position)
        next_map = struct.unpack_from("<I", data, position + 8)[0]
        if map_type == 0:
            start = struct.unpack_from("<H", data, position + 12)[0]
            for cp in range(first_cp, last_cp + 1):
                mapping[cp] = start + cp - first_cp
        elif map_type == 1:
            for entry in range(last_cp - first_cp + 1):
                glyph_index = struct.unpack_from("<H", data, position + 12 + entry * 2)[0]
                if glyph_index != 0xFFFF:
                    mapping[first_cp + entry] = glyph_index
        elif map_type == 2:
            count = struct.unpack_from("<H", data, position + 12)[0]
            for entry in range(count):
                cp, glyph_index = struct.unpack_from(
                    "<HH", data, position + 14 + entry * 4
                )
                mapping[cp] = glyph_index
        if not next_map:
            break
        position = next_map
    return NitroFont(
        glyphs=tuple(glyphs),
        advances=tuple(advances),
        mapping=mapping,
        cell_width=cell_w,
        cell_height=cell_h,
    )


def load_nitro_font(rom: Rom) -> NitroFont:
    raw = None
    for _rom_file, add_data, members in iter_paz_archives(rom):
        if NITRO_FONT_MEMBER in members:
            raw = read_member(add_data, NITRO_FONT_MEMBER)
            break
    if raw is None:
        raise ValueError("fonts.NFTR not found")
    return parse_nitro_font(raw)


def load_small_font(rom: Rom) -> SmallFont:
    from .tex import _palette

    raw = None
    for _rom_file, add_data, members in iter_paz_archives(rom):
        if SMALL_FONT_MEMBER in members:
            raw = read_member(add_data, SMALL_FONT_MEMBER)
            break
    if raw is None:
        raise ValueError("card_font.tex not found")
    palette_size = 8
    pixels = raw[40 + palette_size : 40 + palette_size + 256 * 128 // 2]
    atlas = TextureImage(
        width=256,
        height=128,
        bpp=4,
        palette=_palette(raw, 40, palette_size),
        pixels=pixels,
        pixel_offset=40 + palette_size,
        palette_offset=40,
        palette_size=palette_size,
        palette_last=False,
    )
    return SmallFont(atlas=atlas)


def stamp_small_text(
    pixels: bytearray,
    texture: TextureImage,
    font: SmallFont,
    text: str,
    x: int,
    y: int,
    color_index: int,
) -> None:
    from .tex import set_index

    for position, char in enumerate(text.upper()):
        glyph = font.glyph(char)
        if glyph is None:
            continue
        for gy in range(SMALL_HEIGHT):
            for gx in range(SMALL_GLYPH):
                if glyph[gy][gx]:
                    set_index(pixels, texture, x + position * SMALL_GLYPH + gx, y + gy, color_index)


def render_text(font: GameFont, text: str) -> tuple[int, int, list[list[int]]]:
    """Render text to an index bitmap (0 = transparent, 1 = glyph)."""
    width = GLYPH_WIDTH * len(text)
    height = GLYPH_HEIGHT
    bitmap = [[0] * width for _ in range(height)]
    for position, char in enumerate(text):
        glyph = font.glyph(char)
        if glyph is None:
            continue
        for y in range(height):
            for x in range(GLYPH_WIDTH):
                bitmap[y][position * GLYPH_WIDTH + x] = 1 if glyph[y][x] else 0
    return width, height, bitmap


def stamp_text(
    pixels: bytearray,
    texture: TextureImage,
    font: GameFont,
    text: str,
    x: int,
    y: int,
    color_index: int,
) -> None:
    """Draw ``text`` onto a pixel buffer using the game's 8x16 glyphs."""
    from .tex import set_index
    from .textfmt import to_fullwidth

    for position, char in enumerate(to_fullwidth(text)):
        glyph = font.glyph(char)
        if glyph is None:
            continue
        for gy in range(GLYPH_HEIGHT):
            for gx in range(GLYPH_WIDTH):
                if glyph[gy][gx]:
                    set_index(pixels, texture, x + position * GLYPH_WIDTH + gx, y + gy, color_index)


def save_png(font: GameFont, text: str, path: str | Path) -> Path:
    from PIL import Image

    width, height, bitmap = render_text(font, text)
    image = Image.new("RGB", (width, height))
    pixels = image.load()
    for y in range(height):
        for x in range(width):
            if bitmap[y][x]:
                pixels[x, y] = (font.atlas.palette[1] if len(font.atlas.palette) > 1 else (255, 255, 255))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return path
