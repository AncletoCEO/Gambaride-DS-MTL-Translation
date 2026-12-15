import struct

from tools.nds_translate.font import parse_nitro_font
from tools.nds_translate.tex import TextureImage


def _build_nftr() -> bytes:
    tile = bytearray(48)
    # one 2bpp pixel at cell (0, 0) in the upper-left corner
    tile[0] = 0b11000000
    finf_size = 0x20
    cglp_offset = 0x10 + finf_size
    cglp_size = 0x10 + len(tile)
    cwdh_offset = cglp_offset + cglp_size
    cwdh_size = 20
    cmap_offset = cwdh_offset + cwdh_size
    cmap_size = 24
    total_size = cmap_offset + cmap_size

    data = bytearray(total_size)
    data[0:4] = b"RTFN"
    struct.pack_into("<HHI", data, 4, 0xFEFF, 0x0102, total_size)
    struct.pack_into("<HH", data, 12, 0x10, 3)

    finf = 0x10
    data[finf : finf + 4] = b"FNIF"
    struct.pack_into("<I", data, finf + 4, finf_size)
    struct.pack_into("<BBHBBBB", data, finf + 8, 0, 16, 0, 0, 12, 12, 1)
    struct.pack_into(
        "<III",
        data,
        finf + 0x10,
        cglp_offset + 8,
        cwdh_offset + 8,
        cmap_offset + 8,
    )
    struct.pack_into("<BBBB", data, finf + 0x1C, 16, 13, 13, 0)

    data[cglp_offset : cglp_offset + 4] = b"PLGC"
    struct.pack_into("<I", data, cglp_offset + 4, cglp_size)
    struct.pack_into("<BBHBBBB", data, cglp_offset + 8, 12, 16, 48, 13, 13, 2, 0)
    data[cglp_offset + 16 : cglp_offset + 16 + len(tile)] = tile

    data[cwdh_offset : cwdh_offset + 4] = b"HDWC"
    struct.pack_into("<I", data, cwdh_offset + 4, cwdh_size)
    struct.pack_into("<HH", data, cwdh_offset + 8, 0, 0)
    struct.pack_into("<I", data, cwdh_offset + 12, 0)
    data[cwdh_offset + 16 : cwdh_offset + 19] = bytes([0, 7, 7])

    cmap = cmap_offset
    data[cmap : cmap + 4] = b"PAMC"
    struct.pack_into("<I", data, cmap + 4, cmap_size)
    struct.pack_into("<HHHH", data, cmap + 8, 0x20, 0x20, 0, 0)
    struct.pack_into("<I", data, cmap + 16, 0)
    struct.pack_into("<H", data, cmap + 20, 0)
    return bytes(data)


def test_parse_nitro_font_glyph_and_advance():
    font = parse_nitro_font(_build_nftr())
    glyph = font.glyph(" ")
    assert glyph is not None
    assert glyph[0][0] in (0, 1, 2, 3)
    assert font.advance(" ") == 7
    assert font.text_width("  ") == 14


def test_nitro_font_stamp_draws_pixels():
    font = parse_nitro_font(_build_nftr())
    texture = TextureImage(
        width=16,
        height=16,
        bpp=4,
        palette=tuple((0, 0, 0) for _ in range(16)),
        pixels=bytes(16 * 16 // 2),
        pixel_offset=0,
        palette_offset=0,
        palette_size=0,
        palette_last=False,
    )
    pixels = bytearray(texture.pixels)
    width = font.stamp(pixels, texture, " ", 2, 3, 15)
    assert width == 7
    position = 3 * texture.width + 2
    byte = pixels[position >> 1]
    value = (byte >> 4) if (position & 1) else (byte & 0x0F)
    assert value == 15
