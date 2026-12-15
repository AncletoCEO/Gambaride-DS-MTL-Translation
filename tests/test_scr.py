import struct

from tools.nds_translate.scr import parse_entries, render_scr
from tools.nds_translate.tex import parse


def _char_data():
    palette = b"".join(struct.pack("<H", index * 0x0421) for index in range(16))
    pixels = bytes(128)  # 16x16 4bpp, two 8x8 tiles
    header = bytearray(40)
    header[0:4] = b"tex\x00"
    struct.pack_into("<H", header, 8, 256)
    struct.pack_into("<H", header, 10, 16)
    struct.pack_into("<I", header, 16, 2)
    struct.pack_into("<I", header, 20, 16)
    struct.pack_into("<I", header, 24, 40 + len(palette))
    struct.pack_into("<I", header, 28, len(pixels))
    return bytes(header) + palette + pixels


def _scr_data(entry: int):
    entries = [entry] + [0] * 1023
    return bytes(32) + struct.pack("<1024H", *entries)


def test_parse_entries_flags():
    entry = 5 | (1 << 10) | (1 << 11) | (3 << 12)
    parsed = parse_entries(_scr_data(entry))
    assert parsed[0] == (5, 1, 1, 3)


def test_render_scr_size():
    tileset = parse(_char_data())
    image = render_scr(_scr_data(0), tileset)
    assert image.size == (256, 256)
