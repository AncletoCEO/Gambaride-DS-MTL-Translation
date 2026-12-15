import struct

from tools.nds_translate.tex import parse, parse_4bpp, replace_pixels


def _palette(count: int = 16) -> bytes:
    return b"".join(struct.pack("<H", (index * 0x0421) & 0x7FFF) for index in range(count))


def _header(*, fmt: int, tiles_w: int, tiles_h: int, palette_end: int, pixel_size: int) -> bytes:
    header = bytearray(40)
    header[0:4] = b"tex\x00"
    struct.pack_into("<H", header, 6, 3)
    struct.pack_into("<H", header, 8, fmt)
    struct.pack_into("<H", header, 10, 5)
    struct.pack_into("<I", header, 12, 40)
    struct.pack_into("<I", header, 16, tiles_w)
    struct.pack_into("<I", header, 20, tiles_h)
    struct.pack_into("<I", header, 24, palette_end)
    struct.pack_into("<I", header, 28, pixel_size)
    return bytes(header)


def test_parse_palette_first_4bpp():
    palette = _palette(16)
    pixels = bytes(range(256)) * 8  # 2048 bytes -> 64x64 at 4bpp
    data = _header(fmt=5, tiles_w=8, tiles_h=8, palette_end=40 + len(palette), pixel_size=len(pixels))
    texture = parse(data + palette + pixels)

    assert (texture.width, texture.height, texture.bpp) == (64, 64, 4)
    assert texture.palette[0] == (0, 0, 0)
    assert texture.pixels == pixels
    assert texture.palette_last is False


def test_parse_palette_last_8bpp():
    palette = _palette(16)
    pixels = bytes((index % 16) for index in range(64 * 64))
    data = _header(fmt=6, tiles_w=8, tiles_h=8, palette_end=40 + len(palette), pixel_size=len(pixels))
    texture = parse(data + pixels + palette)

    assert (texture.width, texture.height, texture.bpp) == (64, 64, 8)
    assert texture.palette_last is True
    assert texture.pixels == pixels


def test_replace_pixels_roundtrip():
    palette = _palette(16)
    pixels = bytes(range(256)) * 8
    data = _header(fmt=5, tiles_w=8, tiles_h=8, palette_end=40 + len(palette), pixel_size=len(pixels))
    texture = data + palette + pixels

    assert replace_pixels(texture, parse(texture).pixels) == texture


def test_replace_pixels_rejects_size_change():
    palette = _palette(16)
    pixels = bytes(range(256)) * 8
    data = _header(fmt=5, tiles_w=8, tiles_h=8, palette_end=40 + len(palette), pixel_size=len(pixels))
    texture = data + palette + pixels

    try:
        replace_pixels(texture, pixels[:-1])
    except ValueError as error:
        assert "size" in str(error)
    else:
        raise AssertionError("expected ValueError")


def test_char_texture_is_tiled_and_roundtrips():
    palette = _palette(16)
    pixels = bytes((index * 7) % 256 for index in range(128))  # 16x16 at 4bpp
    header = bytearray(_header(fmt=256, tiles_w=2, tiles_h=16, palette_end=40 + len(palette), pixel_size=len(pixels)))
    struct.pack_into("<H", header, 10, 16)
    data = bytes(header) + palette + pixels
    texture = parse(data)

    assert (texture.width, texture.height, texture.bpp) == (16, 16, 4)
    assert texture.tiled is True
    assert replace_pixels(data, texture.pixels) == data


def test_char_texture_flags4_is_8bpp_tiled_and_roundtrips():
    palette = _palette(256)
    pixels = bytes((index * 13) % 256 for index in range(256 * 192))
    header = bytearray(
        _header(
            fmt=256,
            tiles_w=512,
            tiles_h=1,
            palette_end=40 + len(palette),
            pixel_size=len(pixels),
        )
    )
    struct.pack_into("<H", header, 6, 4)
    struct.pack_into("<H", header, 10, 192)
    data = bytes(header) + palette + pixels
    texture = parse(data)

    assert (texture.width, texture.height, texture.bpp) == (256, 192, 8)
    assert texture.tiled is True
    assert replace_pixels(data, texture.pixels) == data


def test_index_packing_4bpp():
    palette = _palette(16)
    pixels = bytes([0x12, 0x34]) + bytes(2046)
    data = _header(fmt=5, tiles_w=8, tiles_h=8, palette_end=40 + len(palette), pixel_size=len(pixels))
    texture = parse(data + palette + pixels)

    assert texture.index_at(0, 0) == 0x2
    assert texture.index_at(1, 0) == 0x1
    assert texture.index_at(2, 0) == 0x4
    assert texture.index_at(3, 0) == 0x3


def test_parse_4bpp_derives_height_from_pixel_block():
    palette = _palette(256)
    pixels = bytes((index % 16) for index in range(256 * 32 // 2))
    header = bytearray(_header(fmt=5, tiles_w=32, tiles_h=16, palette_end=40 + len(palette), pixel_size=len(pixels)))
    data = bytes(header) + palette + pixels

    texture = parse_4bpp(data)

    assert (texture.width, texture.height, texture.bpp) == (256, 32, 4)
    assert texture.pixels == pixels
    assert replace_pixels(data, texture.pixels, image=texture) == data


def test_parse_4bpp_tall_atlas():
    palette = _palette(256)
    pixels = bytes((index % 16) for index in range(256 * 512 // 2))
    header = bytearray(
        _header(
            fmt=5,
            tiles_w=32,
            tiles_h=16,
            palette_end=40 + len(palette),
            pixel_size=len(pixels),
        )
    )
    data = bytes(header) + palette + pixels

    texture = parse(data)

    assert (texture.width, texture.height, texture.bpp) == (256, 512, 4)
    assert texture.pixels == pixels
