"""Ganbaride ``tex\\0`` texture container.

Header layout (40 bytes) observed on the retail ROM:

- 4 bytes: magic ``tex\\0``
- ``u16 @4`` base
- ``u16 @6`` NDS texture format (flags): 1=8-bit 5-bit index + 3-bit alpha
  (A3I5), 2=2bpp 4-colour, 3=4bpp 16-colour, 4=8bpp 256-colour, 5=TEX4x4
  compressed, 6=8-bit 3-bit index + 5-bit alpha (A5I3)
- ``u16 @8`` width exponent ``S = log2(width) - 3`` → ``width = 8 << fmt``
  (``fmt=256`` means a tiled ``.char`` asset; ``fmt=6`` is the legacy
  adv_font/card_font exception)
- ``u16 @10`` height exponent ``T = log2(height) - 3`` → ``height = 8 << fmt2``
  (for ``fmt=256`` this field is the literal height in pixels)
- ``u32 @12`` header size (40)
- ``u32 @16`` palette block size in bytes (``.char``: width in 8px tiles)
- ``u32 @20`` number of palette banks (``.char``: height in 8px tiles)
- ``u32 @24`` end of the palette block
- ``u32 @28`` pixel data size
- ``u32 @32``/``@36`` reserved

Non-char pixels are stored as a linear raster (2, 4 or 8 bpp). The palette is
RGB555 little endian at offset 40, except for format 6 assets such as
``adv_font.tex``, where the palette follows the pixel block.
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
    palette_index_mask: int = 0
    alpha_shift: int | None = None
    alpha_mask: int = 0

    def _read_texel(self, position: int) -> int:
        if self.bpp == 8:
            return self.pixels[position]
        if self.bpp == 4:
            byte = self.pixels[position >> 1]
            return (byte >> 4) if (position & 1) else (byte & 0x0F)
        if self.bpp == 2:
            byte = self.pixels[position >> 2]
            return (byte >> (2 * (position & 3))) & 0x03
        raise ValueError(f"unsupported bpp {self.bpp}")

    def index_at(self, x: int, y: int) -> int:
        value = self._read_texel(y * self.width + x)
        if self.bpp == 8:
            return value & (self.palette_index_mask or 0xFF)
        if self.bpp == 4:
            return value & 0x0F
        return value & 0x03

    def alpha_at(self, x: int, y: int) -> int:
        if self.alpha_shift is None:
            return 1
        value = self.pixels[y * self.width + x]
        return (value >> self.alpha_shift) & self.alpha_mask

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


FORMAT_BITS = {1: 8, 2: 2, 3: 4, 4: 8, 6: 8}
# Verified against the retail ROM: flags=1 uses a 5-bit palette index and
# 3-bit alpha (palette sizes 16..64 bytes), flags=6 uses a 3-bit index and
# 5-bit alpha (8-colour palette).
FORMAT_INDEX_MASK = {1: 0x1F, 2: 0x03, 3: 0x0F, 4: 0xFF, 6: 0x07}
FORMAT_ALPHA_SHIFT = {1: 5, 6: 3}
FORMAT_ALPHA_MASK = {1: 0x07, 6: 0x1F}


def _legacy_dimensions(data: bytes | bytearray) -> tuple[int, int, int]:
    """Fallback for historical synthetic headers used by old tests/tools."""
    flags = _u16(data, 6)
    tiles_w = _u32(data, 16)
    tiles_h = _u32(data, 20)
    pixel_size = _u32(data, 28)
    fmt = _u16(data, 8)
    palette_size = _u32(data, 24) - HEADER_SIZE

    # Banked 4bpp UI textures whose old header height described one frame while
    # the pixel block held the full image.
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


def _dimensions(data: bytes | bytearray) -> tuple[int, int, int]:
    flags = _u16(data, 6)
    tiles_w = _u32(data, 16)
    tiles_h = _u32(data, 20)
    pixel_size = _u32(data, 28)
    fmt = _u16(data, 8)
    fmt2 = _u16(data, 10)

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

    # Special legacy font assets. card_font.tex uses fmt=6/flags=2 as a 4bpp
    # 256x128 linear atlas with a palette-first 4-colour table; adv_font.tex
    # (fmt=6/flags=3) is a 4bpp 512x256 linear atlas with a palette-first
    # 256-colour bank table and pixels at palette_end.
    if fmt == 6:
        if flags == 2:
            height = 8 << fmt2
            if height and (pixel_size * 2) % height == 0:
                width = pixel_size * 2 // height
                if width > 0:
                    return width, height, 4
            return _legacy_dimensions(data)
        if flags == 3:
            width = 8 << fmt
            height = 8 << fmt2
            if width > 0 and height > 0 and width * height // 2 == pixel_size:
                return width, height, 4
        return _legacy_dimensions(data)

    if flags == 5:
        raise ValueError("TEX4x4 compressed textures are not supported")

    if flags in FORMAT_BITS:
        width = 8 << fmt
        height = 8 << fmt2
        bits = FORMAT_BITS[flags]
        if (width * height * bits) % 8 == 0 and width * height * bits // 8 == pixel_size:
            return width, height, bits

    # Backward compatibility for synthetic headers from older tests that used
    # the palette-size/bank fields as tile dimensions.
    return _legacy_dimensions(data)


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
    ``err_connect.tex``) store a 4bpp linear raster whose width follows the real
    NDS geometry (``8 << fmt``); the height is derived from the pixel block size.
    Legacy tiled/char layouts keep their explicit tile-width fallback.
    """
    if not is_texture(data):
        raise ValueError("not a tex\\0 texture")
    fmt = _u16(data, 8)
    palette_end = _u32(data, 24)
    pixel_size = _u32(data, 28)
    if width is None:
        if fmt in (CHAR_FORMAT, 6):
            tiles_w = _u32(data, 16)
            width = tiles_w * 8 if tiles_w <= 64 else tiles_w
        else:
            width = 8 << fmt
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
    flags = _u16(data, 6)
    fmt = _u16(data, 8)
    palette_end = _u32(data, 24)
    pixel_size = _u32(data, 28)
    width, height, bpp = _dimensions(data)
    palette_size = palette_end - HEADER_SIZE

    palette_last = fmt == 6 and flags == 3 and bpp == 8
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
    palette_index_mask = 0
    alpha_shift = None
    alpha_mask = 0
    if fmt not in (CHAR_FORMAT, 6):
        palette_index_mask = FORMAT_INDEX_MASK.get(flags, 0)
        alpha_shift = FORMAT_ALPHA_SHIFT.get(flags)
        alpha_mask = FORMAT_ALPHA_MASK.get(flags, 0)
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
        palette_index_mask=palette_index_mask,
        alpha_shift=alpha_shift,
        alpha_mask=alpha_mask,
    )


def set_index(pixels: bytearray, image: "TextureImage", x: int, y: int, index: int) -> None:
    if not (0 <= x < image.width and 0 <= y < image.height):
        return
    position = y * image.width + x
    if image.bpp == 8:
        if image.alpha_shift is not None:
            mask = image.palette_index_mask or 0xFF
            pixels[position] = (pixels[position] & (~mask & 0xFF)) | (index & mask)
        else:
            pixels[position] = index & 0xFF
    elif image.bpp == 4:
        byte_index = position >> 1
        if position & 1:
            pixels[byte_index] = (pixels[byte_index] & 0x0F) | ((index & 0x0F) << 4)
        else:
            pixels[byte_index] = (pixels[byte_index] & 0xF0) | (index & 0x0F)
    elif image.bpp == 2:
        byte_index = position >> 2
        shift = 2 * (position & 3)
        pixels[byte_index] = (
            (pixels[byte_index] & ~(0x03 << shift)) | ((index & 0x03) << shift)
        )
    else:
        raise ValueError(f"unsupported bpp {image.bpp}")


def set_texel(
    pixels: bytearray,
    image: "TextureImage",
    x: int,
    y: int,
    index: int,
    alpha: int | None = None,
) -> None:
    """Set a full 8-bit texel, including alpha for A3I5/A5I3 formats."""
    if not (0 <= x < image.width and 0 <= y < image.height):
        return
    if image.bpp == 8 and image.alpha_shift is not None:
        if alpha is None:
            alpha = image.alpha_mask
        value = ((alpha & image.alpha_mask) << image.alpha_shift) | (
            index & image.palette_index_mask
        )
        pixels[y * image.width + x] = value
        return
    set_index(pixels, image, x, y, index)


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
        if image.bpp == 4:
            stored = _tile4(pixels, image.width, image.height)
        elif image.bpp == 8:
            stored = _tile8(pixels, image.width, image.height)
        else:
            raise ValueError(f"cannot tile {image.bpp}bpp pixels")
    else:
        stored = pixels
    output[image.pixel_offset : image.pixel_offset + len(stored)] = stored
    return bytes(output)


def to_image(data: bytes | bytearray):
    """Return a Pillow image (RGBA for A3I5/A5I3, RGB otherwise; dev-only)."""
    from PIL import Image

    image = parse(data)
    if image.alpha_shift is not None:
        picture = Image.new("RGBA", (image.width, image.height))
        out = picture.load()
        max_alpha = image.alpha_mask or 1
        for y in range(image.height):
            for x in range(image.width):
                alpha = round(image.alpha_at(x, y) * 255 / max_alpha)
                out[x, y] = (*image.rgb_at(x, y), alpha)
        return picture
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
                if image.alpha_shift is not None:
                    set_texel(pixels, image, x, y, index, image.alpha_mask)
                else:
                    pixels[position] = index
            elif image.bpp == 4:
                byte_index = position >> 1
                if position & 1:
                    pixels[byte_index] = (pixels[byte_index] & 0x0F) | (index << 4)
                else:
                    pixels[byte_index] = (pixels[byte_index] & 0xF0) | (index & 0x0F)
            elif image.bpp == 2:
                byte_index = position >> 2
                shift = 2 * (position & 3)
                pixels[byte_index] = (
                    (pixels[byte_index] & ~(0x03 << shift)) | ((index & 0x03) << shift)
                )
    return bytes(pixels)
