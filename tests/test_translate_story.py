from __future__ import annotations

import hashlib
import json
import struct

import translate


def _cmd(arg0: int, arg1: int) -> bytes:
    return translate.pack_command(arg0, arg1)


def _fixed(opcode: int) -> bytes:
    return struct.pack("<HH", opcode, 0xFEFE)


def _story_member() -> bytes:
    header = _fixed(0x622D)
    first = (
        _cmd(2, 131)
        + translate.encode_text_insn(translate.encode_ascii_payload("Hi"))
        + _cmd(4, 0)
    )
    prefix = _fixed(0x6300)
    second = (
        _cmd(2, 1)
        + prefix
        + translate.encode_text_insn(translate.encode_ascii_payload("Yo"))
        + _cmd(4, 0)
    )
    return header + first + second + _fixed(0x622D)


def _make_add(member_name: str, member_data: bytes, extra: tuple[str, bytes] | None = None) -> bytes:
    payloads = [(member_name, member_data)]
    if extra is not None:
        payloads.append(extra)
    table = 0x20
    names_position = table + len(payloads) * 32
    name_offsets = []
    for name, _payload in payloads:
        name_offsets.append(names_position)
        names_position += len(name) + 1
    cursor = (names_position + 15) & ~15
    offsets = []
    for _name, payload in payloads:
        cursor = (cursor + 15) & ~15
        offsets.append((cursor, len(payload)))
        cursor += len(payload)
    add = bytearray(cursor)
    add[0:4] = b"add\x00"
    add[4] = 4
    struct.pack_into("<I", add, 8, table)
    struct.pack_into("<I", add, 12, table)
    struct.pack_into("<I", add, 16, len(payloads))
    struct.pack_into("<I", add, 20, len(add))
    for index, ((name, payload), (offset, size), name_offset) in enumerate(
        zip(payloads, offsets, name_offsets)
    ):
        position = table + index * 32
        struct.pack_into("<I", add, position, offset)
        struct.pack_into("<I", add, position + 4, size)
        struct.pack_into("<I", add, position + 16, name_offset)
        encoded = name.encode("latin1") + b"\x00"
        add[name_offset : name_offset + len(encoded)] = encoded
        add[offset : offset + len(payload)] = payload
    return bytes(add)


EXTRA_MEMBER = ("map.bin", b"MAPDATA-0123456789")


def _write_rom(tmp_path):
    fat_offset = 0x200
    raw = bytearray(0x20000)
    struct.pack_into("<I", raw, 0x48, fat_offset)
    struct.pack_into("<I", raw, 0x4C, 0x400)
    member = _story_member()
    add = _make_add("adt_test.bin", member, EXTRA_MEMBER)
    compressed = translate.compress(add, bits_per_unit=16, window_limit=256)
    slot = len(compressed) + 0x40
    raw[0x1000 : 0x1000 + len(compressed)] = compressed
    struct.pack_into("<II", raw, fat_offset + 5 * 8, 0x1000, 0x1000 + slot)
    rom_path = tmp_path / "input.nds"
    rom_path.write_bytes(bytes(raw))
    return raw, rom_path, member, fat_offset, add


def _rows(member: bytes):
    prefix = _fixed(0x6300).hex()
    return [
        {
            "id": "P0001",
            "member": "adt_test.bin",
            "paz": "adt_test.paz",
            "offset": 4,
            "speaker": 131,
            "english": "Edited pure page.",
            "source_sha256": "test",
            "block_end": 4 + 32,
            "pure": True,
            "prefix": "",
            "preserve_interior": False,
        },
        {
            "id": "P0002",
            "member": "adt_test.bin",
            "paz": "adt_test.paz",
            "offset": 36,
            "speaker": 1,
            "english": "Edited mixed page.",
            "source_sha256": "test",
            "block_end": 72,
            "pure": False,
            "prefix": prefix,
            "preserve_interior": False,
        },
    ]


def _write_data_dir(data_dir, rows, member_blocks=None):
    data_dir.mkdir()
    (data_dir / "patches.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "files": [
                    {
                        "file_id": 5,
                        "paz": "adt_test.paz",
                        "members": {},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (data_dir / "translations.jsonl").write_text("", encoding="utf-8")
    (data_dir / "story-edited.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )
    (data_dir / "story-edited-meta.json").write_text(
        json.dumps({"member_blocks": member_blocks or {"adt_test.bin": len(rows)}}),
        encoding="utf-8",
    )


def _decode_member(rom: bytes, fat_offset: int, file_id: int) -> bytes:
    start, end = struct.unpack_from("<II", rom, fat_offset + file_id * 8)
    add = translate.decompress(rom[start:end])
    for name, offset, size in translate.parse_add(add):
        if name == "adt_test.bin":
            return bytes(add[offset : offset + size])
    raise AssertionError("adt_test.bin not found")


def test_translate_applies_story_override_with_trampolines(
    tmp_path, monkeypatch, capsys
):
    raw, rom_path, member, fat_offset, original_add = _write_rom(tmp_path)
    data_dir = tmp_path / "data"
    rows = _rows(member)
    _write_data_dir(data_dir, rows)
    monkeypatch.setattr(translate, "SUPPORTED_SHA1", hashlib.sha1(bytes(raw)).hexdigest())
    monkeypatch.setattr(translate, "load_data_dir", lambda: data_dir)
    out_path = tmp_path / "out.nds"

    assert translate.main([str(rom_path), "--out", str(out_path), "--strict"]) == 0
    output = capsys.readouterr().out
    assert "Story:     2 blocks in 1 members" in output

    new_member = _decode_member(out_path.read_bytes(), fat_offset, 5)
    assert new_member[:4] == _fixed(0x622D)
    assert new_member[72:76] == _fixed(0x622D)

    code1 = translate.compile_dialogue_block(131, "Edited pure page.")
    jump1 = new_member[4:12]
    assert jump1[:4] == b"\x03\x00\xfe\xfe"
    delta1 = int.from_bytes(jump1[4:8], "little", signed=True)
    target1 = 4 + 4 + delta1
    assert new_member[target1 : target1 + len(code1)] == code1
    return1 = target1 + len(code1)
    ret_delta1 = int.from_bytes(new_member[return1 + 4 : return1 + 8], "little", signed=True)
    assert return1 + 4 + ret_delta1 == 36

    base2 = translate.compile_dialogue_block(1, "Edited mixed page.")
    expected2 = base2[:12] + _fixed(0x6300) + base2[12:]
    jump2 = new_member[36:44]
    assert jump2[:4] == b"\x03\x00\xfe\xfe"
    delta2 = int.from_bytes(jump2[4:8], "little", signed=True)
    target2 = 36 + 4 + delta2
    assert new_member[target2 : target2 + len(expected2)] == expected2
    return2 = target2 + len(expected2)
    ret_delta2 = int.from_bytes(new_member[return2 + 4 : return2 + 8], "little", signed=True)
    assert return2 + 4 + ret_delta2 == 72

    rom_out = out_path.read_bytes()
    fat_offset_out = struct.unpack_from("<I", rom_out, 0x48)[0]
    start, end = struct.unpack_from("<II", rom_out, fat_offset_out + 5 * 8)
    new_add = translate.decompress(rom_out[start:end])
    entries = {name: (offset, size) for name, offset, size in translate.parse_add(new_add)}
    assert set(entries) == {"adt_test.bin", "map.bin"}
    map_offset, map_size = entries["map.bin"]
    assert bytes(new_add[map_offset : map_offset + map_size]) == EXTRA_MEMBER[1]
    assert len(new_add) < len(original_add) + len(new_member) - 20


def test_translate_story_rejects_missing_layout_metadata_strict(
    tmp_path, monkeypatch, capsys
):
    raw, rom_path, member, _fat_offset, _original_add = _write_rom(tmp_path)
    rows = _rows(member)
    del rows[0]["block_end"]
    data_dir = tmp_path / "data"
    _write_data_dir(data_dir, rows)
    monkeypatch.setattr(translate, "SUPPORTED_SHA1", hashlib.sha1(bytes(raw)).hexdigest())
    monkeypatch.setattr(translate, "load_data_dir", lambda: data_dir)
    out_path = tmp_path / "out.nds"

    assert translate.main([str(rom_path), "--out", str(out_path), "--strict"]) == 1
    captured = capsys.readouterr()
    assert "missing field 'block_end'" in captured.err
    assert "Story:     0 blocks in 0 members (1 errors)" in captured.out


def test_translate_story_rejects_member_block_count_mismatch_strict(
    tmp_path, monkeypatch, capsys
):
    raw, rom_path, member, _fat_offset, _original_add = _write_rom(tmp_path)
    data_dir = tmp_path / "data"
    _write_data_dir(data_dir, _rows(member), member_blocks={"adt_test.bin": 1})
    monkeypatch.setattr(translate, "SUPPORTED_SHA1", hashlib.sha1(bytes(raw)).hexdigest())
    monkeypatch.setattr(translate, "load_data_dir", lambda: data_dir)
    out_path = tmp_path / "out.nds"

    assert translate.main([str(rom_path), "--out", str(out_path), "--strict"]) == 1
    captured = capsys.readouterr()
    assert "expected 1 blocks, got 2" in captured.err


def test_translate_auto_discovers_supported_rom(tmp_path, monkeypatch, capsys):
    raw, rom_path, member, _fat_offset, _original_add = _write_rom(tmp_path)
    data_dir = tmp_path / "data"
    _write_data_dir(data_dir, _rows(member))
    monkeypatch.setattr(translate, "SUPPORTED_SHA1", hashlib.sha1(bytes(raw)).hexdigest())
    monkeypatch.setattr(translate, "load_data_dir", lambda: data_dir)
    monkeypatch.setattr(translate, "rom_search_roots", lambda: [tmp_path])

    assert translate.main(["--strict"]) == 0
    output = capsys.readouterr().out
    assert f"Found ROM: {rom_path.resolve()}" in output
    assert "Story:     2 blocks in 1 members" in output
    expected_out = rom_path.with_name(rom_path.stem + ".en.nds")
    assert expected_out.is_file()


def test_translate_auto_discovery_rejects_unsupported_roms(tmp_path, monkeypatch, capsys):
    raw, rom_path, _member, _fat_offset, _original_add = _write_rom(tmp_path)
    monkeypatch.setattr(translate, "SUPPORTED_SHA1", "0" * 40)
    monkeypatch.setattr(translate, "rom_search_roots", lambda: [tmp_path])

    assert translate.main([]) == 2
    captured = capsys.readouterr()
    assert "none matches the supported SHA-1" in captured.err
    assert not rom_path.with_name(rom_path.stem + ".en.nds").exists()
