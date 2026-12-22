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


def _real_header(*, flags: int, fmt: int, fmt2: int, palette_size: int, pixel_size: int) -> bytes:
    header = bytearray(40)
    header[0:4] = b"tex\x00"
    struct.pack_into("<H", header, 6, flags)
    struct.pack_into("<H", header, 8, fmt)
    struct.pack_into("<H", header, 10, fmt2)
    struct.pack_into("<I", header, 12, 40)
    struct.pack_into("<I", header, 16, palette_size)
    struct.pack_into("<I", header, 20, 1)
    struct.pack_into("<I", header, 24, 40 + palette_size)
    struct.pack_into("<I", header, 28, pixel_size)
    return bytes(header)


def test_real_nds_geometry_4bpp_and_8bpp():
    palette = _palette(16)
    pixels4 = bytes((index % 16) for index in range(256 * 64 // 2))
    data4 = _real_header(flags=3, fmt=5, fmt2=3, palette_size=len(palette), pixel_size=len(pixels4))
    texture4 = parse(data4 + palette + pixels4)
    assert (texture4.width, texture4.height, texture4.bpp) == (256, 64, 4)
    assert replace_pixels(data4 + palette + pixels4, texture4.pixels) == data4 + palette + pixels4

    palette8 = _palette(256)
    pixels8 = bytes((index % 256) for index in range(256 * 128))
    data8 = _real_header(flags=4, fmt=5, fmt2=4, palette_size=len(palette8), pixel_size=len(pixels8))
    texture8 = parse(data8 + palette8 + pixels8)
    assert (texture8.width, texture8.height, texture8.bpp) == (256, 128, 8)


def test_real_nds_geometry_2bpp_lsb_first():
    palette = _palette(4)
    pixels = bytearray(16 * 16 // 4)
    pixels[0] = 0b11100100
    data = _real_header(flags=2, fmt=1, fmt2=1, palette_size=len(palette), pixel_size=len(pixels))
    texture = parse(data + palette + bytes(pixels))
    assert (texture.width, texture.height, texture.bpp) == (16, 16, 2)
    assert [texture.index_at(x, 0) for x in range(4)] == [0, 1, 2, 3]


def test_real_nds_a3i5_and_a5i3_packing():
    palette = _palette(32)
    pixels = bytearray(32 * 16)
    pixels[0] = (5 << 5) | 9
    data = _real_header(flags=1, fmt=2, fmt2=1, palette_size=len(palette), pixel_size=len(pixels))
    texture = parse(data + palette + bytes(pixels))
    assert (texture.width, texture.height, texture.bpp) == (32, 16, 8)
    assert texture.index_at(0, 0) == 9
    assert texture.alpha_at(0, 0) == 5

    pixels6 = bytearray(16 * 8)
    pixels6[0] = (21 << 3) | 4
    data6 = _real_header(flags=6, fmt=1, fmt2=0, palette_size=16, pixel_size=len(pixels6))
    texture6 = parse(data6 + _palette(8) + bytes(pixels6))
    assert (texture6.width, texture6.height, texture6.bpp) == (16, 8, 8)
    assert texture6.index_at(0, 0) == 4
    assert texture6.alpha_at(0, 0) == 21


def test_legacy_font_layouts_are_preserved():
    palette = _palette(256)
    pixels = bytes(512 * 256 // 2)
    header = bytearray(
        _real_header(flags=3, fmt=6, fmt2=5, palette_size=512, pixel_size=len(pixels))
    )
    struct.pack_into("<I", header, 16, 32)
    struct.pack_into("<I", header, 20, 16)
    adv = parse(bytes(header) + palette[:512] + pixels)
    assert (adv.width, adv.height, adv.bpp) == (512, 256, 4)
    assert adv.palette_last is False
    assert adv.pixel_offset == 552
    assert adv.pixels == pixels

    small_palette = _palette(4)
    small_pixels = bytes(256 * 128 // 2)
    header = bytearray(
        _real_header(flags=2, fmt=6, fmt2=4, palette_size=8, pixel_size=len(small_pixels))
    )
    struct.pack_into("<I", header, 16, 8)
    struct.pack_into("<I", header, 20, 1)
    card = parse(bytes(header) + small_palette + small_pixels)
    assert (card.width, card.height, card.bpp) == (256, 128, 4)
    assert card.palette_last is False
