"""Story font glyphs and text rendering for Ganbaride UI work.

``adv_font.bin`` lists the 512 characters of the font in atlas order: 32
columns x 16 rows, each glyph 8x16 pixels. ``adv_font.tex`` is the matching
256x256 8bpp atlas. This module exposes the glyph bitmaps so UI textures can be
redrawn with the game's own font.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .paz.add import read_member
from .paz.ganbaride import iter_paz_archives
from .rom import Rom
from .tex import TextureImage, parse as parse_texture

COLUMNS = 32
ROWS = 16
GLYPH_WIDTH = 8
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


def _decode_table(data: bytes) -> tuple[str, ...]:
    table = data[TABLE_OFFSET:]
    chars: list[str] = []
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
