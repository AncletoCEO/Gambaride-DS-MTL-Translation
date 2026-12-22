import struct

from tools.nds_translate.paz.add import (
    append_member,
    parse,
    read_member,
    replace_member_compact,
)


def _make_add() -> bytearray:
    data = bytearray(0x100)
    data[0:4] = b"add\x00"
    data[4] = 1
    struct.pack_into("<I", data, 8, 0x20)
    struct.pack_into("<I", data, 16, 2)
    entries = [
        (0x80, 4, 0x60, "alpha.bin", b"AAAA"),
        (0x90, 4, 0x70, "beta.bin", b"BBBB"),
    ]
    for index, (offset, size, name_offset, name, payload) in enumerate(entries):
        position = 0x20 + index * 32
        struct.pack_into("<I", data, position, offset)
        struct.pack_into("<I", data, position + 4, size)
        struct.pack_into("<I", data, position + 16, name_offset)
        data[name_offset : name_offset + len(name)] = name.encode("latin1")
        data[offset : offset + size] = payload
    return data


def test_append_member_grows_without_moving_existing_members():
    data = _make_add()
    old_alpha = read_member(data, "alpha.bin")
    new_offset = append_member(data, "beta.bin", b"CCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCC")
    assert new_offset % 4 == 0
    entries = {entry.name: entry for entry in parse(data)}
    assert entries["alpha.bin"].offset == 0x80
    assert entries["alpha.bin"].size == 4
    assert read_member(data, "alpha.bin") == old_alpha
    assert entries["beta.bin"].offset == new_offset
    assert entries["beta.bin"].size == 37
    assert read_member(data, "beta.bin") == b"C" * 37


def test_replace_member_compact_rebuilds_offsets_and_total_size():
    data = _make_add()
    struct.pack_into("<I", data, 20, len(data))
    old_beta = read_member(data, "beta.bin")
    replace_member_compact(data, "alpha.bin", b"Z" * 64)
    entries = {entry.name: entry for entry in parse(data)}
    assert entries["alpha.bin"].size == 64
    assert entries["alpha.bin"].offset % 16 == 0
    assert entries["beta.bin"].offset % 16 == 0
    assert read_member(data, "alpha.bin") == b"Z" * 64
    assert read_member(data, "beta.bin") == old_beta
    assert len(data) < 0x100
    assert struct.unpack_from("<I", data, 20)[0] == len(data)
