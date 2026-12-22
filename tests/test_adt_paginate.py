import struct

import pytest

from tools.nds_translate.adt import parse_strict_instructions, text_records
from tools.nds_translate.adt_paginate import (
    block_layout,
    build_compiled_blocks,
    canonical_ws,
    compile_dialogue_block,
    encode_ascii_payload,
    encode_text_insn,
    find_dialogue_blocks,
    impure_opcodes,
    paginate_english,
    patch_adt_with_trampolines,
)


def test_paginate_wraps_at_15_and_limits_two_lines():
    text = "This is a much longer test line with several words to paginate"
    screens = paginate_english(text)
    assert screens
    assert all(len(screen) <= 2 for screen in screens)
    lines = [line for screen in screens for line in screen]
    assert all(len(line) <= 15 for line in lines)
    assert canonical_ws(" ".join(lines)) == canonical_ws(text)


def test_paginate_hyphenates_long_words_reversibly():
    word = "Domonchoujougensho"
    screens = paginate_english(word)
    lines = [line for screen in screens for line in screen]
    assert all(len(line) <= 15 for line in lines)
    assert any(line.endswith("-") for line in lines)
    assert canonical_ws(" ".join(lines)) == word


def test_compile_dialogue_block_structure_and_alignment():
    english = (
        "This is a much longer test line with several words to paginate "
        "across multiple screens cleanly."
    )
    code = compile_dialogue_block(131, english)
    assert len(code) % 4 == 0
    instructions = parse_strict_instructions(code)
    assert instructions[0].opcode == 0x6001
    assert struct.unpack_from("<I", code, instructions[0].offset + 4)[0] == 2
    assert struct.unpack_from("<I", code, instructions[0].offset + 8)[0] == 131
    assert instructions[-1].opcode == 0x6001
    assert struct.unpack_from("<I", code, instructions[-1].offset + 4)[0] == 4
    records = text_records(code)
    assert records
    assert all(len(record.text) <= 15 for record in records)
    assert canonical_ws(" ".join(record.text for record in records)) == canonical_ws(
        english
    )
    for record in records:
        raw_start = record.prefix_offset - 1
        raw_end = record.file_offset + record.byte_len + 1
        raw = code[raw_start:raw_end]
        assert raw[:4] == b"\x00\x60\xfe\xfe"
        assert raw[-1] == 0x00
        payload = raw[4:-1]
        assert b"\x00" not in payload
        assert len(payload.rstrip(b" ")) <= 15
        assert len(raw) % 4 == 0


def test_encoding_pads_with_spaces_not_nul():
    payload = encode_ascii_payload("Hi")
    assert payload == b"Hi "
    instruction = encode_text_insn(payload)
    assert instruction.startswith(b"\x00\x60\xfe\xfeHi \x00")
    assert len(instruction) % 4 == 0


def _fixed_opcode(opcode: int) -> bytes:
    return struct.pack("<HH", opcode, 0xFEFE)


def _simple_member() -> tuple[bytes, int, int]:
    block = bytearray()
    block += struct.pack("<HHII", 0x6001, 0xFEFE, 2, 131)
    block += encode_text_insn(encode_ascii_payload("Hi"))
    block += struct.pack("<HHII", 0x6001, 0xFEFE, 4, 0)
    data = bytearray()
    for opcode in (0x622D, 0x6232, 0x6244, 0x6247):
        data += _fixed_opcode(opcode)
    start = len(data)
    data += block
    end = len(data)
    data += _fixed_opcode(0x622D)
    return bytes(data), start, end


def test_trampoline_keeps_original_offsets_and_returns():
    data, start, end = _simple_member()
    parse_strict_instructions(data)
    new_code = compile_dialogue_block(131, "Hello world")
    patched = patch_adt_with_trampolines(data, {(start, end): new_code})
    assert len(patched) > len(data)
    assert patched[end:len(data)] == data[end:]
    assert patched[len(data):].startswith(new_code)
    jump = patched[start : start + 8]
    assert jump[:4] == b"\x03\x00\xfe\xfe"
    delta = int.from_bytes(jump[4:8], "little", signed=True)
    target = start + 4 + delta
    assert target == len(data)
    assert patched[target : target + len(new_code)] == new_code
    return_offset = target + len(new_code)
    ret = patched[return_offset : return_offset + 8]
    assert ret[:4] == b"\x03\x00\xfe\xfe"
    ret_delta = int.from_bytes(ret[4:8], "little", signed=True)
    assert return_offset + 4 + ret_delta == end
    assert patched[start + 8 : end] == b"\x00" * (end - start - 8)


def test_trampoline_interior_targets_raise_or_preserve():
    block = bytearray()
    block += struct.pack("<HHII", 0x6001, 0xFEFE, 2, 131)
    block += encode_text_insn(encode_ascii_payload("Hi"))
    block += struct.pack("<HHII", 0x6001, 0xFEFE, 4, 0)
    start = 0x20
    end = start + len(block)
    data = bytearray()
    table_offset = len(data)
    data += struct.pack("<HHII", 0x621F, 0xFEFE, 0, 1)
    data += struct.pack("<I", start + 8)
    while len(data) < start:
        data += _fixed_opcode(0x622D)
    assert len(data) == start
    data += block
    data += _fixed_opcode(0x622D)
    assert len(data) >= end + 4
    data = bytes(data)
    parse_strict_instructions(data)
    new_code = compile_dialogue_block(131, "Hello")
    with pytest.raises(ValueError, match="incoming targets"):
        patch_adt_with_trampolines(data, {(start, end): new_code})
    patched = patch_adt_with_trampolines(
        data, {(start, end): new_code}, preserve_interior=True
    )
    assert patched[start + 8 : end] == data[start + 8 : end]


def _pure_block(text: str = "Hi") -> bytes:
    block = bytearray()
    block += struct.pack("<HHII", 0x6001, 0xFEFE, 2, 131)
    block += encode_text_insn(encode_ascii_payload(text))
    block += struct.pack("<HHII", 0x6001, 0xFEFE, 4, 0)
    return bytes(block)


def test_build_compiled_blocks_uses_offset_key_not_ja_text():
    first = _pure_block("Hi")
    second = _pure_block("Hi")
    data = first + second
    blocks = find_dialogue_blocks(data)
    assert len(blocks) == 2
    offset_map = {
        ("adt_test.bin", blocks[0].start): "First variant",
        ("adt_test.bin", blocks[1].start): "Second variant",
    }
    compiled = build_compiled_blocks(
        data,
        member_name="adt_test.bin",
        english_by_offset=offset_map,
        impure_policy="raise",
    )
    assert [item.english for item in compiled] == ["First variant", "Second variant"]
    assert all(item.key is None for item in compiled)
    for item in compiled:
        reconstructed = " ".join(
            record.text for record in text_records(item.code)
        )
        assert canonical_ws(reconstructed) == canonical_ws(item.english)


def test_trampoline_reclaim_fits_compiled_code_inside_dead_bytes():
    original = bytearray()
    original += _fixed_opcode(0x622D)
    start = len(original)
    original += struct.pack("<HHII", 0x6001, 0xFEFE, 2, 131)
    original += encode_text_insn(b"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"[:28])
    original += struct.pack("<HHII", 0x6001, 0xFEFE, 4, 0)
    end = len(original)
    original += _fixed_opcode(0x622D)
    data = bytes(original)
    parse_strict_instructions(data)
    new_code = compile_dialogue_block(131, "Hello")
    patched = patch_adt_with_trampolines(
        data, {(start, end): new_code}, preserve_interior=True, reclaim=True
    )
    assert len(patched) == len(data)
    jump = patched[start : start + 8]
    target = start + 4 + int.from_bytes(jump[4:8], "little", signed=True)
    assert start + 8 <= target < end
    assert patched[target : target + len(new_code)] == new_code
    return_op = target + len(new_code)
    ret_delta = int.from_bytes(patched[return_op + 4 : return_op + 8], "little", signed=True)
    assert return_op + 4 + ret_delta == end
    assert patched[end:] == data[end:]


def test_block_layout_reports_pure_mixed_and_interior_flags():
    pure = _fixed_opcode(0x622D) + _pure_block("Hi")
    pure_layout = block_layout(pure)
    assert len(pure_layout) == 1
    assert pure_layout[0] == {
        "offset": 4,
        "end": len(pure),
        "speaker": 131,
        "pure": True,
        "prefix": "",
        "preserve_interior": False,
    }

    prefix = _fixed_opcode(0x6300) + _fixed_opcode(0x6232)
    mixed_block = (
        struct.pack("<HHII", 0x6001, 0xFEFE, 2, 1)
        + prefix
        + encode_text_insn(encode_ascii_payload("Hi"))
        + struct.pack("<HHII", 0x6001, 0xFEFE, 4, 0)
    )
    mixed = mixed_block + _fixed_opcode(0x622D)
    mixed_layout = block_layout(mixed)
    assert len(mixed_layout) == 1
    assert mixed_layout[0]["pure"] is False
    assert mixed_layout[0]["prefix"] == prefix.hex()
    assert mixed_layout[0]["speaker"] == 1

    start = 0x20
    table = struct.pack("<HHII", 0x621F, 0xFEFE, 0, 1) + struct.pack("<I", start + 8)
    interior = bytearray(table)
    while len(interior) < start:
        interior += _fixed_opcode(0x622D)
    assert len(interior) == start
    interior += _pure_block("Hi")
    interior += _fixed_opcode(0x622D)
    interior_layout = block_layout(bytes(interior))
    assert len(interior_layout) == 1
    assert interior_layout[0]["preserve_interior"] is True


def test_impure_block_policies_skip_or_preserve_prefix():
    block = bytearray()
    block += struct.pack("<HHII", 0x6001, 0xFEFE, 2, 1)
    prefix = _fixed_opcode(0x6300) + _fixed_opcode(0x6232)
    block += prefix
    block += encode_text_insn(encode_ascii_payload("Hi"))
    block += struct.pack("<HHII", 0x6001, 0xFEFE, 4, 0)
    data = bytes(block)
    blocks = find_dialogue_blocks(data)
    assert len(blocks) == 1 and not blocks[0].pure
    assert impure_opcodes(blocks[0]) == (0x6300, 0x6232)
    offset_map = {("adt_test.bin", blocks[0].start): "Edited page"}
    with pytest.raises(ValueError, match="opcodes"):
        build_compiled_blocks(
            data,
            member_name="adt_test.bin",
            english_by_offset=offset_map,
            impure_policy="raise",
        )
    skipped: list[dict[str, object]] = []
    assert (
        build_compiled_blocks(
            data,
            member_name="adt_test.bin",
            english_by_offset=offset_map,
            impure_policy="skip",
            skipped_out=skipped,
        )
        == []
    )
    assert skipped[0]["opcodes"] == [0x6300, 0x6232]
    compiled = build_compiled_blocks(
        data,
        member_name="adt_test.bin",
        english_by_offset=offset_map,
        impure_policy="preserve_prefix",
    )
    assert len(compiled) == 1
    code = compiled[0].code
    parse_strict_instructions(code)
    assert code[12 : 12 + len(prefix)] == prefix
    reconstructed = " ".join(record.text for record in text_records(code))
    assert canonical_ws(reconstructed) == canonical_ws("Edited page")
