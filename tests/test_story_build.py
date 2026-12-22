import struct

import pytest

from tools.nds_translate.adt import parse_strict_instructions
from tools.nds_translate.adt_paginate import (
    compile_dialogue_block,
    encode_ascii_payload,
    encode_text_insn,
)
from tools.nds_translate.story_build import build_member
from tools.nds_translate.story_import import StoryPage, StoryValidation


def _cmd(arg0: int, arg1: int) -> bytes:
    return struct.pack("<HHII", 0x6001, 0xFEFE, arg0, arg1)


def _pure_block(text: str, speaker: int) -> bytes:
    return (
        _cmd(2, speaker)
        + encode_text_insn(encode_ascii_payload(text))
        + _cmd(4, 0)
    )


def _prefix_block(prefix: bytes, text: str, speaker: int) -> bytes:
    return (
        _cmd(2, speaker)
        + prefix
        + encode_text_insn(encode_ascii_payload(text))
        + _cmd(4, 0)
    )


def _make_validation(member: str, page1_offset: int, page2_offset: int):
    pages = {
        "P0001": StoryPage(
            id="P0001",
            member=member,
            paz="adt_test.paz",
            offset=page1_offset,
            speaker=131,
            japanese="テスト",
            english="old",
            cached=True,
            needs_translation=False,
        ),
        "P0002": StoryPage(
            id="P0002",
            member=member,
            paz="adt_test.paz",
            offset=page2_offset,
            speaker=1,
            japanese="テスト",
            english="old",
            cached=True,
            needs_translation=False,
        ),
    }
    by_offset = {
        (member, page1_offset): "Edited pure page.",
        (member, page2_offset): "Edited mixed page.",
    }
    page_by_offset = {
        (member, page1_offset): pages["P0001"],
        (member, page2_offset): pages["P0002"],
    }
    edited = {page_id: by_offset[(page.member, page.offset)] for page_id, page in pages.items()}
    return StoryValidation(
        edited=edited,
        pages=pages,
        by_offset=by_offset,
        page_by_offset=page_by_offset,
        summary={"pages": 2},
    )


def test_build_member_compiles_pure_and_preserves_mixed_prefix():
    prefix = struct.pack("<HH", 0x6300, 0xFEFE) + struct.pack("<HH", 0x6232, 0xFEFE)
    pure = _pure_block("Hi", 131)
    mixed = _prefix_block(prefix, "Yo", 1)
    data = pure + mixed
    parse_strict_instructions(data)
    validation = _make_validation("adt_test.bin", 0, len(pure))
    new_member, report = build_member(
        "adt_test.bin",
        "adt_test.paz",
        data,
        data,
        validation,
        set(range(0x20, 0x7F)),
    )
    assert report["blocks"] == 2
    assert report["compiled"] == 2
    assert report["skipped_impure"] == 0
    assert report["mixed_blocks"][0]["page_id"] == "P0002"
    assert report["mixed_blocks"][0]["opcodes"] == [0x6300, 0x6232]
    expected_pure = compile_dialogue_block(131, "Edited pure page.")
    base_mixed = compile_dialogue_block(1, "Edited mixed page.")
    expected_mixed = base_mixed[:12] + prefix + base_mixed[12:]

    def check_block(start: int, end: int, code: bytes) -> None:
        jump = new_member[start : start + 8]
        assert jump[:4] == b"\x03\x00\xfe\xfe"
        target = start + 4 + int.from_bytes(jump[4:8], "little", signed=True)
        assert new_member[target : target + len(code)] == code
        return_op = target + len(code)
        delta = int.from_bytes(new_member[return_op + 4 : return_op + 8], "little", signed=True)
        assert return_op + 4 + delta == end

    check_block(0, len(pure), expected_pure)
    check_block(len(pure), len(data), expected_mixed)
    assert prefix in new_member


def test_build_member_rejects_non_prefix_impure_block():
    prefix = struct.pack("<HH", 0x6300, 0xFEFE)
    text = encode_text_insn(encode_ascii_payload("Hi"))
    mixed = _cmd(2, 1) + text + prefix + text + _cmd(4, 0)
    pure = _pure_block("Hi", 131)
    data = pure + mixed
    parse_strict_instructions(data)
    validation = _make_validation("adt_test.bin", 0, len(pure))
    with pytest.raises(ValueError, match="non-prefix"):
        build_member(
            "adt_test.bin",
            "adt_test.paz",
            data,
            data,
            validation,
            set(range(0x20, 0x7F)),
        )
