"""Ganbaride ``tex\\0`` texture container.

Layout observed on the retail ROM:

- 4 bytes: magic ``tex\\0``
- ``u16 @4`` base, ``u16 @6`` flags (3/4/2)
- ``u16 @8`` format (5 = palette first, 6 = palette last, 256 = char asset)
- ``u16 @10`` secondary format value
- ``u32 @12`` header size (40)
- ``u32 @16`` width, ``u32 @20`` height (in 8x8 tiles when > 1)
- ``u32 @24`` end of the palette block
- ``u32 @28`` pixel data size
- ``u32 @32``/``@36`` reserved

Pixels are stored as a linear raster (not 8x8 tiled) and are 4 or 8 bpp.
The palette is RGB555 little endian and sits at offset 40, except for format 6
assets (the dialogue font atlas), where the palette follows the pixel block.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

MAGIC = b"tex\x00"
HEADER_SIZE = 40


def _u16(data: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def _u32(data: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


@dataclass(frozen=True)
class TextureImage:
    width: int
    height: int
    bpp: int
    palette: tuple[tuple[int, int, int], ...]
    pixels: bytes
    pixel_offset: int
    palette_offset: int
    palette_size: int
    palette_last: bool
    tiled: bool = False

    def index_at(self, x: int, y: int) -> int:
        if self.bpp == 8:
            return self.pixels[y * self.width + x]
        byte = self.pixels[(y * self.width + x) >> 1]
        return (byte >> 4) if (x & 1) else (byte & 0x0F)

    def rgb_at(self, x: int, y: int) -> tuple[int, int, int]:
        index = self.index_at(x, y)
        if 0 <= index < len(self.palette):
            return self.palette[index]
        return (255, 0, 255)


def is_texture(data: bytes | bytearray) -> bool:
    return len(data) >= HEADER_SIZE and data[:4] == MAGIC


CHAR_FORMAT = 256


def _bpp_for(pixel_size: int, width: int, height: int) -> int | None:
    if width <= 0 or height <= 0:
        return None
    for bpp in (4, 8):
        if width * height * bpp // 8 == pixel_size and (width * height * bpp) % 8 == 0:
            return bpp
    return None


def _dimensions(data: bytes | bytearray) -> tuple[int, int, int]:
    flags = _u16(data, 6)
    tiles_w = _u32(data, 16)
    tiles_h = _u32(data, 20)
    pixel_size = _u32(data, 28)
    fmt = _u16(data, 8)
    fmt2 = _u16(data, 10)
    palette_size = _u32(data, 24) - HEADER_SIZE

    if fmt == CHAR_FORMAT:
        bpp = 8 if flags == 4 else 4
        if fmt2 <= 0:
            raise ValueError("cannot infer char texture dimensions")
        height = fmt2
        if flags == 4:
            width = pixel_size // height if pixel_size % height == 0 else 0
        else:
            width = tiles_w * 8
        if width and width * height * bpp // 8 == pixel_size and (width * height * bpp) % 8 == 0:
            return width, height, bpp
        for width in (tiles_w * 8, tiles_w):
            for candidate in (4, 8):
                if width * height * candidate // 8 == pixel_size:
                    return width, height, candidate
        raise ValueError("cannot infer char texture dimensions")

    # Banked 4bpp UI textures (16-colour palette banks, 512-byte palette)
    # whose header height field describes a single frame while the pixel block
    # holds the full image (e.g. button3D.tex, menu_card2.tex, mes_scan.tex,
    # err_connect.tex, mmenu_under0.tex).
    if (
        fmt == 5
        and flags == 3
        and tiles_w == 32
        and tiles_h == 16
        and palette_size == 512
        and pixel_size > 0
        and (pixel_size * 2) % (tiles_w * 8) == 0
    ):
        return tiles_w * 8, pixel_size * 2 // (tiles_w * 8), 4

    if tiles_h > 1:
        width = tiles_w * 8
        height = tiles_h * 8
        bpp = _bpp_for(pixel_size, width, height)
        if bpp:
            return width, height, bpp

    # Stretchable/sprites: the width field is in tiles for small assets and in
    # pixels for full-screen backgrounds. The height comes from the pixel size.
    width = tiles_w * 8 if tiles_w <= 64 else tiles_w
    for bpp in (8, 4):
        denominator = width * bpp
        if not denominator or (pixel_size * 8) % denominator:
            continue
        height = (pixel_size * 8) // denominator
        if 0 < height <= 2048:
            return width, height, bpp

    if tiles_h > 1:
        for bpp in (8, 4):
            denominator = tiles_w * 8 * bpp
            if denominator and (pixel_size * 8) % denominator == 0:
                height = (pixel_size * 8) // denominator
                if 0 < height <= 2048:
                    return tiles_w * 8, height, bpp
    raise ValueError("cannot infer texture dimensions")


def _palette(data: bytes | bytearray, offset: int, size: int) -> tuple[tuple[int, int, int], ...]:
    colors = []
    for index in range(size // 2):
        value = _u16(data, offset + index * 2)
        colors.append(
            (
                (value & 0x1F) * 255 // 31,
                ((value >> 5) & 0x1F) * 255 // 31,
                ((value >> 10) & 0x1F) * 255 // 31,
            )
        )
    return tuple(colors)


def _untile4(data: bytes, width: int, height: int) -> bytes:
    output = bytearray(width * height // 2)
    tiles_w = width // 8
    for ty in range(height // 8):
        for tx in range(tiles_w):
            base = (ty * tiles_w + tx) * 32
            for y in range(8):
                for x in range(8):
                    byte = data[base + y * 4 + (x >> 1)]
                    value = (byte >> 4) if (x & 1) else (byte & 0x0F)
                    position = (ty * 8 + y) * width + tx * 8 + x
                    target = position >> 1
                    if position & 1:
                        output[target] = (output[target] & 0x0F) | (value << 4)
                    else:
                        output[target] = (output[target] & 0xF0) | value
    return bytes(output)


def _untile8(data: bytes, width: int, height: int) -> bytes:
    output = bytearray(width * height)
    tiles_w = width // 8
    for ty in range(height // 8):
        for tx in range(tiles_w):
            base = (ty * tiles_w + tx) * 64
            for y in range(8):
                src = base + y * 8
                dst = (ty * 8 + y) * width + tx * 8
                output[dst : dst + 8] = data[src : src + 8]
    return bytes(output)


def _tile8(data: bytes, width: int, height: int) -> bytes:
    output = bytearray(width * height)
    tiles_w = width // 8
    for ty in range(height // 8):
        for tx in range(tiles_w):
            base = (ty * tiles_w + tx) * 64
            for y in range(8):
                src = (ty * 8 + y) * width + tx * 8
                dst = base + y * 8
                output[dst : dst + 8] = data[src : src + 8]
    return bytes(output)


def _tile4(data: bytes, width: int, height: int) -> bytes:
    output = bytearray(width * height // 2)
    tiles_w = width // 8
    for ty in range(height // 8):
        for tx in range(tiles_w):
            base = (ty * tiles_w + tx) * 32
            for y in range(8):
                for x in range(8):
                    position = (ty * 8 + y) * width + tx * 8 + x
                    byte = data[position >> 1]
                    value = (byte >> 4) if (position & 1) else (byte & 0x0F)
                    target = base + y * 4 + (x >> 1)
                    if x & 1:
                        output[target] = (output[target] & 0x0F) | (value << 4)
                    else:
                        output[target] = (output[target] & 0xF0) | value
    return bytes(output)


def parse_4bpp(data: bytes | bytearray, *, width: int | None = None) -> TextureImage:
    """Decode a banked 4bpp texture (fmt 5/6 with 16-colour palette banks).

    Several UI assets (``menu_card2.tex``, ``mes_scan.tex``, ``button3D.tex``,
    ``err_connect.tex``) store a 4bpp linear raster whose height is derived from
    the pixel block size. ``parse()`` guesses 8bpp for them because the header
    width/height fields describe one 256x128 frame while the block holds the
    full 256x256 (or 256x64) image.
    """
    if not is_texture(data):
        raise ValueError("not a tex\\0 texture")
    fmt = _u16(data, 8)
    palette_end = _u32(data, 24)
    pixel_size = _u32(data, 28)
    if width is None:
        tiles_w = _u32(data, 16)
        width = tiles_w * 8 if tiles_w <= 64 else tiles_w
    if not width or (pixel_size * 2) % width:
        raise ValueError("cannot infer 4bpp texture dimensions")
    height = pixel_size * 2 // width
    palette_size = palette_end - HEADER_SIZE
    palette_last = fmt == 6
    if palette_last:
        palette_offset = len(data) - palette_size
        pixel_offset = HEADER_SIZE
    else:
        palette_offset = HEADER_SIZE
        pixel_offset = palette_end
    if pixel_offset + pixel_size > len(data):
        raise ValueError("pixel block outside the texture")
    pixels = bytes(data[pixel_offset : pixel_offset + pixel_size])
    return TextureImage(
        width=width,
        height=height,
        bpp=4,
        palette=_palette(data, palette_offset, palette_size),
        pixels=pixels,
        pixel_offset=pixel_offset,
        palette_offset=palette_offset,
        palette_size=palette_size,
        palette_last=palette_last,
        tiled=False,
    )


def parse(data: bytes | bytearray) -> TextureImage:
    if not is_texture(data):
        raise ValueError("not a tex\\0 texture")
    fmt = _u16(data, 8)
    palette_end = _u32(data, 24)
    pixel_size = _u32(data, 28)
    width, height, bpp = _dimensions(data)
    palette_size = palette_end - HEADER_SIZE

    palette_last = fmt == 6
    if palette_last:
        palette_offset = len(data) - palette_size
        pixel_offset = HEADER_SIZE
    else:
        palette_offset = HEADER_SIZE
        pixel_offset = palette_end

    if pixel_offset + pixel_size > len(data):
        raise ValueError("pixel block outside the texture")
    pixels = bytes(data[pixel_offset : pixel_offset + pixel_size])
    tiled = fmt == CHAR_FORMAT
    if tiled:
        if bpp == 4:
            pixels = _untile4(pixels, width, height)
        elif bpp == 8:
            pixels = _untile8(pixels, width, height)
    return TextureImage(
        width=width,
        height=height,
        bpp=bpp,
        palette=_palette(data, palette_offset, palette_size),
        pixels=pixels,
        pixel_offset=pixel_offset,
        palette_offset=palette_offset,
        palette_size=palette_size,
        palette_last=palette_last,
        tiled=tiled,
    )


def set_index(pixels: bytearray, image: "TextureImage", x: int, y: int, index: int) -> None:
    if not (0 <= x < image.width and 0 <= y < image.height):
        return
    position = y * image.width + x
    if image.bpp == 8:
        pixels[position] = index & 0xFF
    else:
        byte_index = position >> 1
        if x & 1:
            pixels[byte_index] = (pixels[byte_index] & 0x0F) | ((index & 0x0F) << 4)
        else:
            pixels[byte_index] = (pixels[byte_index] & 0xF0) | (index & 0x0F)


def fill_rect(
    pixels: bytearray, image: "TextureImage", x: int, y: int, width: int, height: int, index: int
) -> None:
    for row in range(y, y + height):
        for column in range(x, x + width):
            set_index(pixels, image, column, row, index)


def replace_pixels(
    data: bytes | bytearray, pixels: bytes, *, image: TextureImage | None = None
) -> bytes:
    """Write a pixel block of the same size back into the texture."""
    if image is None:
        image = parse(data)
    if len(pixels) != len(image.pixels):
        raise ValueError(
            f"pixel block must keep its size ({len(image.pixels)}); got {len(pixels)}"
        )
    output = bytearray(data)
    if image.tiled:
        stored = _tile4(pixels, image.width, image.height) if image.bpp == 4 else _tile8(pixels, image.width, image.height)
    else:
        stored = pixels
    output[image.pixel_offset : image.pixel_offset + len(stored)] = stored
    return bytes(output)


def to_image(data: bytes | bytearray):
    """Return a Pillow RGB image (Pillow is a development-only dependency)."""
    from PIL import Image

    image = parse(data)
    picture = Image.new("RGB", (image.width, image.height))
    out = picture.load()
    for y in range(image.height):
        for x in range(image.width):
            out[x, y] = image.rgb_at(x, y)
    return picture


def save_png(data: bytes | bytearray, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    to_image(data).save(path)
    return path


def indices_from_image(path: str | Path, image: TextureImage) -> bytes:
    """Convert an edited image back to a pixel block using the texture palette."""
    from PIL import Image

    picture = Image.open(path).convert("RGB")
    if picture.size != (image.width, image.height):
        raise ValueError(
            f"image must be {image.width}x{image.height}; got {picture.size}"
        )
    lookup = {color: index for index, color in enumerate(image.palette)}
    pixels = bytearray(len(image.pixels))
    for y in range(image.height):
        for x in range(image.width):
            color = picture.getpixel((x, y))
            index = lookup.get(color)
            if index is None:
                raise ValueError(f"color {color} is not in the texture palette")
            position = y * image.width + x
            if image.bpp == 8:
                pixels[position] = index
            else:
                byte_index = position >> 1
                if x & 1:
                    pixels[byte_index] = (pixels[byte_index] & 0x0F) | (index << 4)
                else:
                    pixels[byte_index] = (pixels[byte_index] & 0xF0) | (index & 0x0F)
    return bytes(pixels)
