from __future__ import annotations

import hashlib
import json
import struct

import translate


def _make_add(member_name: str, member_data: bytes) -> bytes:
    add = bytearray(0x60 + len(member_data))
    add[0:4] = b"add\x00"
    add[4] = 4
    struct.pack_into("<I", add, 8, 0x20)
    struct.pack_into("<I", add, 16, 1)
    struct.pack_into("<I", add, 0x20, 0x60)
    struct.pack_into("<I", add, 0x24, len(member_data))
    struct.pack_into("<I", add, 0x30, 0x40)
    name = member_name.encode("latin1") + b"\x00"
    add[0x40 : 0x40 + len(name)] = name
    add[0x60 : 0x60 + len(member_data)] = member_data
    return bytes(add)


def _write_archive(raw: bytearray, fat_offset: int, file_id: int, start: int, end: int, member_data: bytes) -> None:
    add = _make_add("file.bin", member_data)
    compressed = translate.compress(add, bits_per_unit=16, window_limit=256)
    assert len(compressed) <= end - start
    raw[start : start + len(compressed)] = compressed
    struct.pack_into("<II", raw, fat_offset + file_id * 8, start, end)


def _decode_member(rom: bytes, fat_offset: int, file_id: int) -> bytes:
    start = struct.unpack_from("<I", rom, fat_offset + file_id * 8)[0]
    end = struct.unpack_from("<I", rom, fat_offset + file_id * 8 + 4)[0]
    add = translate.decompress(rom[start:end])
    for name, offset, size in translate.parse_add(add):
        if name == "file.bin":
            return bytes(add[offset : offset + size])
    raise AssertionError("file.bin not found")


def test_translate_patches_texture_only_paz_and_applies_all_texture_patches(tmp_path, monkeypatch, capsys):
    fat_offset = 0x200
    raw = bytearray(0x4000)
    struct.pack_into("<I", raw, 0x48, fat_offset)
    struct.pack_into("<I", raw, 0x4C, 0x400)
    _write_archive(raw, fat_offset, 5, 0x1000, 0x1800, b"AAAA\x00\x00\x00\x00")
    _write_archive(raw, fat_offset, 7, 0x2000, 0x2800, b"01234567")

    rom_path = tmp_path / "input.nds"
    out_path = tmp_path / "output.nds"
    rom_path.write_bytes(bytes(raw))

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "patches.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "files": [
                    {
                        "file_id": 5,
                        "paz": "text.paz",
                        "members": {"file.bin": [{"k": "k1", "o": 0, "l": 4}]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (data_dir / "translations.jsonl").write_text('{"k": "k1", "t": "HI"}\n', encoding="utf-8")
    texture_patches = {
        "schema": 1,
        "patches": [
            {"paz": "text.paz", "file_id": 5, "member": "file.bin", "bytes": [[5, 90]]},
            {
                "paz": "texonly.paz",
                "file_id": 7,
                "member": "file.bin",
                "bytes": [[0, 123], [3, 200], [7, 255]],
            },
        ],
    }
    (data_dir / "texture-patches.json").write_text(json.dumps(texture_patches), encoding="utf-8")

    monkeypatch.setattr(translate, "SUPPORTED_SHA1", hashlib.sha1(bytes(raw)).hexdigest())
    monkeypatch.setattr(translate, "load_data_dir", lambda: data_dir)

    assert translate.main([str(rom_path), "--out", str(out_path), "--strict"]) == 0
    output = capsys.readouterr().out
    assert "Texture patches applied: 2/2" in output

    output_rom = out_path.read_bytes()
    text_member = _decode_member(output_rom, fat_offset, 5)
    assert text_member[:4] == b"HI  "
    assert text_member[5] == 90

    for entry in texture_patches["patches"]:
        member = _decode_member(output_rom, fat_offset, int(entry["file_id"]))
        for offset, value in entry["bytes"]:
            assert member[int(offset)] == int(value)


def test_translate_reports_missing_texture_member_in_strict_mode(tmp_path, monkeypatch, capsys):
    fat_offset = 0x200
    raw = bytearray(0x2400)
    struct.pack_into("<I", raw, 0x48, fat_offset)
    struct.pack_into("<I", raw, 0x4C, 0x400)
    _write_archive(raw, fat_offset, 7, 0x1000, 0x1800, b"01234567")
    rom_path = tmp_path / "input.nds"
    rom_path.write_bytes(bytes(raw))
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "patches.json").write_text(json.dumps({"schema": 1, "files": []}), encoding="utf-8")
    (data_dir / "translations.jsonl").write_text("", encoding="utf-8")
    (data_dir / "texture-patches.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "patches": [
                    {"paz": "texonly.paz", "file_id": 7, "member": "missing.bin", "bytes": [[0, 1]]}
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(translate, "SUPPORTED_SHA1", hashlib.sha1(bytes(raw)).hexdigest())
    monkeypatch.setattr(translate, "load_data_dir", lambda: data_dir)
    assert translate.main([str(rom_path), "--out", str(tmp_path / "out.nds"), "--strict"]) == 1
    output = capsys.readouterr()
    assert "Texture patches applied: 0/1 (1 missing)" in output.out


def _write_empty_data_dir(data_dir, texture_patches=None, text_files=None):
    data_dir.mkdir()
    (data_dir / "patches.json").write_text(
        json.dumps({"schema": 1, "files": text_files or []}), encoding="utf-8"
    )
    (data_dir / "translations.jsonl").write_text("", encoding="utf-8")
    (data_dir / "texture-patches.json").write_text(
        json.dumps({"schema": 1, "patches": texture_patches or []}), encoding="utf-8"
    )


def test_translate_appends_texture_only_archive_when_compressed_grows(
    tmp_path, monkeypatch, capsys
):
    fat_offset = 0x200
    raw = bytearray(0x4000)
    struct.pack_into("<I", raw, 0x48, fat_offset)
    struct.pack_into("<I", raw, 0x4C, 0x400)
    add = _make_add("file.bin", b"A" * 512)
    compressed = translate.compress(add, bits_per_unit=16, window_limit=256)
    slot = len(compressed) + 1
    raw[0x1000 : 0x1000 + len(compressed)] = compressed
    struct.pack_into("<II", raw, fat_offset + 7 * 8, 0x1000, 0x1000 + slot)
    rom_path = tmp_path / "input.nds"
    rom_path.write_bytes(bytes(raw))
    data_dir = tmp_path / "data"
    patched_bytes = [[index, (index * 73 + 19) & 0xFF] for index in range(512)]
    _write_empty_data_dir(
        data_dir,
        texture_patches=[
            {"paz": "texonly.paz", "file_id": 7, "member": "file.bin", "bytes": patched_bytes}
        ],
    )
    monkeypatch.setattr(translate, "SUPPORTED_SHA1", hashlib.sha1(bytes(raw)).hexdigest())
    monkeypatch.setattr(translate, "load_data_dir", lambda: data_dir)

    assert translate.main([str(rom_path), "--out", str(tmp_path / "out.nds"), "--strict"]) == 0
    output = capsys.readouterr().out
    assert "(1 appended)" in output
    assert "Texture patches applied: 1/1" in output
    output_rom = (tmp_path / "out.nds").read_bytes()
    assert output_rom[0x14] == 0 and output_rom[0x15:0x18] == b"\x00\x00\x00"
    member = _decode_member(output_rom, fat_offset, 7)
    assert member == bytes(value for _, value in patched_bytes)


def test_translate_fat_zero_texture_only_fails_strict(tmp_path, monkeypatch, capsys):
    fat_offset = 0x200
    raw = bytearray(0x3000)
    struct.pack_into("<I", raw, 0x48, fat_offset)
    struct.pack_into("<I", raw, 0x4C, 0x400)
    rom_path = tmp_path / "input.nds"
    rom_path.write_bytes(bytes(raw))
    data_dir = tmp_path / "data"
    _write_empty_data_dir(
        data_dir,
        texture_patches=[{"paz": "texonly.paz", "file_id": 7, "member": "file.bin", "bytes": [[0, 1]]}],
    )
    monkeypatch.setattr(translate, "SUPPORTED_SHA1", hashlib.sha1(bytes(raw)).hexdigest())
    monkeypatch.setattr(translate, "load_data_dir", lambda: data_dir)

    assert translate.main([str(rom_path), "--out", str(tmp_path / "out.nds"), "--strict"]) == 1
    output = capsys.readouterr().out
    assert "Texture patches applied: 0/1 (1 missing)" in output


def test_translate_out_of_range_fat_fails_strict(tmp_path, monkeypatch, capsys):
    fat_offset = 0x200
    raw = bytearray(0x3000)
    struct.pack_into("<I", raw, 0x48, fat_offset)
    struct.pack_into("<I", raw, 0x4C, 0x400)
    struct.pack_into("<II", raw, fat_offset + 7 * 8, 0x2800, 0x4000)
    rom_path = tmp_path / "input.nds"
    rom_path.write_bytes(bytes(raw))
    data_dir = tmp_path / "data"
    _write_empty_data_dir(
        data_dir,
        texture_patches=[{"paz": "texonly.paz", "file_id": 7, "member": "file.bin", "bytes": [[0, 1]]}],
    )
    monkeypatch.setattr(translate, "SUPPORTED_SHA1", hashlib.sha1(bytes(raw)).hexdigest())
    monkeypatch.setattr(translate, "load_data_dir", lambda: data_dir)

    assert translate.main([str(rom_path), "--out", str(tmp_path / "out.nds"), "--strict"]) == 1
    output = capsys.readouterr().out
    assert "Texture patches applied: 0/1 (1 missing)" in output


def test_translate_corrupt_lzs_fails_strict(tmp_path, monkeypatch, capsys):
    fat_offset = 0x200
    raw = bytearray(0x3000)
    struct.pack_into("<I", raw, 0x48, fat_offset)
    struct.pack_into("<I", raw, 0x4C, 0x400)
    struct.pack_into("<II", raw, fat_offset + 7 * 8, 0x1000, 0x1040)
    raw[0x1000:0x1040] = b"\xff" * 0x40
    rom_path = tmp_path / "input.nds"
    rom_path.write_bytes(bytes(raw))
    data_dir = tmp_path / "data"
    _write_empty_data_dir(
        data_dir,
        texture_patches=[{"paz": "texonly.paz", "file_id": 7, "member": "file.bin", "bytes": [[0, 1]]}],
    )
    monkeypatch.setattr(translate, "SUPPORTED_SHA1", hashlib.sha1(bytes(raw)).hexdigest())
    monkeypatch.setattr(translate, "load_data_dir", lambda: data_dir)

    assert translate.main([str(rom_path), "--out", str(tmp_path / "out.nds"), "--strict"]) == 1
    output = capsys.readouterr().out
    assert "Texture patches applied: 0/1 (1 missing)" in output


def test_translate_text_archive_error_fails_strict(tmp_path, monkeypatch, capsys):
    fat_offset = 0x200
    raw = bytearray(0x3000)
    struct.pack_into("<I", raw, 0x48, fat_offset)
    struct.pack_into("<I", raw, 0x4C, 0x400)
    struct.pack_into("<II", raw, fat_offset + 5 * 8, 0x1000, 0x1040)
    raw[0x1000:0x1040] = b"\xff" * 0x40
    rom_path = tmp_path / "input.nds"
    rom_path.write_bytes(bytes(raw))
    data_dir = tmp_path / "data"
    _write_empty_data_dir(
        data_dir,
        text_files=[
            {
                "file_id": 5,
                "paz": "text.paz",
                "members": {"file.bin": [{"k": "k1", "o": 0, "l": 2}]},
            }
        ],
    )
    monkeypatch.setattr(translate, "SUPPORTED_SHA1", hashlib.sha1(bytes(raw)).hexdigest())
    monkeypatch.setattr(translate, "load_data_dir", lambda: data_dir)

    assert translate.main([str(rom_path), "--out", str(tmp_path / "out.nds"), "--strict"]) == 1
    output = capsys.readouterr().out
    assert "archive errors: 1" in output


def test_texture_patches_json_schema():
    path = __import__("pathlib").Path(__file__).resolve().parents[1] / "data/ganbaride/texture-patches.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload.keys() == {"schema", "patches"}
    assert payload["schema"] == 1
    patches = payload["patches"]
    assert isinstance(patches, list) and patches
    seen = set()
    for entry in patches:
        assert set(entry) == {"paz", "file_id", "member", "bytes"}
        assert isinstance(entry["paz"], str) and entry["paz"].endswith(".paz")
        assert isinstance(entry["file_id"], int) and entry["file_id"] > 0
        assert isinstance(entry["member"], str) and entry["member"]
        key = (entry["file_id"], entry["member"])
        assert key not in seen
        seen.add(key)
        assert isinstance(entry["bytes"], list) and entry["bytes"]
        for offset, value in entry["bytes"]:
            assert isinstance(offset, int) and offset >= 0
            assert isinstance(value, int) and 0 <= value <= 255
