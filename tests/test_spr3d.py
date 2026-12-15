import struct

from tools.nds_translate.spr3d import parse_spr3d, unique_rects


def _quad(x, y, w, h, u, v, flags_a=0, flags_b=0):
    return struct.pack(
        "<HHhhhhHHHH", flags_a, flags_b, x, y, w, h, u, v, abs(w), abs(h)
    )


def test_parse_spr3d_records_and_unique_rects():
    record0 = struct.pack("<II", 2, 36 + 8) + _quad(-8, 4, 16, 16, 1, 2) + _quad(
        0, 0, -16, -16, 1, 2, flags_b=2
    )
    record1 = struct.pack("<II", 1, 36 + len(record0) + 8) + _quad(0, 0, 8, 8, 30, 40)
    table = struct.pack("<3I", 36, 36 + len(record0), 0xFFFFFFFF)
    header = struct.pack("<4sIIIII", b"spr\x00", 0, 2, 2, 24, 0)
    data = header + table + record0 + record1

    records = parse_spr3d(data)

    assert len(records) == 2
    assert len(records[0]) == 2
    assert records[0][0].rect == (1, 2, 16, 16)
    assert records[0][1].rect == (1, 2, 16, 16)
    assert records[1][0].rect == (30, 40, 8, 8)
    assert unique_rects(records) == [(1, 2, 16, 16), (30, 40, 8, 8)]
