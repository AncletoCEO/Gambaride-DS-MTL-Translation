import struct

from tools.nds_translate.adt import (
    is_known_decoy,
    opcode_words,
    pointer_candidates,
    text_payload_mask,
    text_records,
)


def _opcode(offset: int, opcode: int) -> bytes:
    return struct.pack("<HH", opcode, 0xFEFE)


def test_text_records_and_opcode_words_skip_text_payload():
    data = bytearray(0x90)
    data[0x10:0x14] = _opcode(0x10, 0x6222)
    data[0x60:0x64] = b"\x00\x60\xfe\xfe"
    data[0x64:0x68] = b"\x82\xb1\x82\xb1"
    data[0x68] = 0x00
    records = text_records(bytes(data))
    assert len(records) == 1
    assert records[0].file_offset == 0x64
    assert records[0].text == "ここ"
    blocked = text_payload_mask(bytes(data), records)
    assert blocked[0x64] and blocked[0x68]
    words = opcode_words(bytes(data), records)
    assert (0x10, 0x6222) in words
    # The inline text command word remains visible as an opcode.
    assert (0x60, 0x6000) in words


def test_pointer_candidates_report_context_and_decoys():
    data = bytearray(0x300)
    data[0x200:0x204] = _opcode(0x200, 0x6222)
    data[0x210:0x214] = _opcode(0x210, 0x6222)
    struct.pack_into("<I", data, 0x21c, 0x200)  # opcode + 12 -> inline pointer
    data[0x40:0x44] = _opcode(0x40, 0x6303)
    struct.pack_into("<I", data, 0x44, 0x200)  # opcode + 4 -> known decoy
    candidates = pointer_candidates(bytes(data))
    by_offset = {candidate.offset: candidate for candidate in candidates}
    assert by_offset[0x21c].opcode == 0x6222
    assert by_offset[0x21c].operand_offset == 12
    assert not is_known_decoy(by_offset[0x21c].opcode, by_offset[0x21c].operand_offset)
    assert by_offset[0x44].opcode == 0x6303
    assert by_offset[0x44].operand_offset == 4
    assert is_known_decoy(by_offset[0x44].opcode, by_offset[0x44].operand_offset)
