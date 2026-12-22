import struct

import pytest

from tools.nds_translate.adt import (
    collect_all_targets,
    parse_strict_instructions,
    text_records,
)


def _op(offset, opcode, *args):
    return struct.pack("<HH" + "I" * len(args), opcode, 0xFEFE, *args)


def test_text_records_accept_odd_ascii_payload():
    data = bytearray(0x20)
    data[0x00:0x04] = b"\x00\x60\xfe\xfe"
    data[0x04:0x07] = b"ABC"
    data[0x07] = 0x00
    records = text_records(bytes(data))
    assert len(records) == 1
    assert records[0].byte_len == 3
    assert records[0].text == "ABC"


def test_parse_strict_instructions_and_collect_targets():
    data = bytearray(0x34)
    data[0x00:0x0C] = _op(0x00, 0x6001, 1, 2)
    data[0x0C:0x14] = struct.pack("<HHi", 0x0003, 0xFEFE, 4)  # target 0x14
    data[0x14:0x18] = _op(0x14, 0x0000)
    data[0x18:0x1C] = b"\x00\x60\xfe\xfe"
    data[0x1C:0x1F] = b"ABC"
    data[0x1F] = 0
    data[0x20:0x34] = _op(0x20, 0x6222, 0, 1, 0x0C, 0x14)
    instructions = parse_strict_instructions(bytes(data))
    assert [(ins.offset, ins.opcode, ins.size) for ins in instructions] == [
        (0x00, 0x6001, 12),
        (0x0C, 0x0003, 8),
        (0x14, 0x0000, 4),
        (0x18, 0x6000, 8),
        (0x20, 0x6222, 20),
    ]
    targets = collect_all_targets(bytes(data), instructions)
    assert 0x14 in targets
    assert 0x0C in targets


def test_parse_strict_instructions_rejects_orphan_bytes():
    data = bytearray(0x10)
    data[0x00:0x04] = _op(0x00, 0x6300)
    with pytest.raises(ValueError):
        parse_strict_instructions(bytes(data))
