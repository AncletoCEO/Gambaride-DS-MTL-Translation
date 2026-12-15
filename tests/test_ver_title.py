import struct

from tools.nds_translate.menu_edit import edit_ver_title_char
from tools.nds_translate.tex import parse


def test_edit_ver_title_char_preserves_shape_and_changes_pixels():
    palette = b"".join(
        struct.pack("<H", ((index * 73) & 0x1F) | (((index * 151) & 0x1F) << 5) | (((index * 199) & 0x1F) << 10))
        for index in range(256)
    )
    pixel_size = 256 * 192
    header = bytearray(40)
    header[0:4] = b"tex\x00"
    struct.pack_into("<H", header, 6, 4)
    struct.pack_into("<H", header, 8, 256)
    struct.pack_into("<H", header, 10, 192)
    struct.pack_into("<I", header, 12, 40)
    struct.pack_into("<I", header, 16, 512)
    struct.pack_into("<I", header, 20, 1)
    struct.pack_into("<I", header, 24, 40 + len(palette))
    struct.pack_into("<I", header, 28, pixel_size)
    pixels = bytes((index * 7) % 256 for index in range(pixel_size))
    data = bytes(header) + palette + pixels

    edited = edit_ver_title_char(data, 3)

    texture = parse(edited)
    assert (texture.width, texture.height, texture.bpp) == (256, 192, 8)
    assert len(edited) == len(data)
    assert edited != data
    assert texture.index_at(128, 98) != parse(data).index_at(128, 98)
