from __future__ import annotations

import json

from tools.nds_translate.batches import make_batches
from tools.nds_translate.manifest import build_manifest, tm_key
from tools.nds_translate.rom import RomFile
from tools.nds_translate.scanner import StringHit


class FakeRom:
    def summary(self) -> dict[str, object]:
        return {
            "path": "fake.nds",
            "title": "FAKE",
            "game_code": "TEST",
            "maker_code": "00",
            "size": 1000,
            "sha1": "0" * 40,
            "file_count": 1,
        }


def hit(offset: int, text: str) -> StringHit:
    payload = text.encode("shift_jis")
    return StringHit(
        file_offset=offset,
        byte_len=len(payload),
        text=text,
        char_count=len(text),
        jp_count=len(text),
        ascii_count=0,
    )


def make_manifest() -> dict[str, object]:
    rom_file = RomFile(id=1, name="_Data/Event/Script/01_00.dat", start=1000, end=2000)
    return build_manifest(
        FakeRom(),  # type: ignore[arg-type]
        [(rom_file, [hit(10, "こんにちは"), hit(30, "ありがとう")])],
    )


def test_manifest_offsets_point_at_text() -> None:
    manifest = make_manifest()
    first = manifest["strings"][0]
    assert first["file_offset"] == 10
    assert first["prefix_offset"] == 1010
    assert first["rom_offset"] == 1011
    assert first["byte_len"] == 10
    assert first["tm_key"] == tm_key("こんにちは")


def test_manifest_counts_and_ids() -> None:
    manifest = make_manifest()
    assert [entry["id"] for entry in manifest["strings"]] == [0, 1]
    assert manifest["counts"]["total_strings"] == 2
    assert manifest["counts"]["unique_strings"] == 2
    assert manifest["counts"]["files_with_text"] == 1
    assert manifest["counts"]["by_directory"]["Event"] == 2


def test_manifest_duplicate_keys() -> None:
    rom_file = RomFile(id=1, name="_Data/Event/Script/01_00.dat", start=1000, end=2000)
    manifest = build_manifest(
        FakeRom(),  # type: ignore[arg-type]
        [(rom_file, [hit(10, "こんにちは"), hit(30, "こんにちは")])],
    )
    assert manifest["counts"]["unique_strings"] == 1
    assert manifest["counts"]["duplicate_instances"] == 1


def test_batches_group_by_file_and_keep_context() -> None:
    manifest = make_manifest()
    batches = make_batches(manifest, max_strings=1)
    assert len(batches) == 2
    assert batches[0]["items"][0]["prev"] is None
    assert batches[0]["items"][0]["next"] == "ありがとう"
    assert batches[1]["items"][0]["prev"] == "こんにちは"
    assert batches[1]["items"][0]["next"] is None


def test_batches_json_serializable() -> None:
    batches = make_batches(make_manifest(), max_strings=10)
    json.dumps(batches, ensure_ascii=False)
    assert batches[0]["context"]["file"] == "_Data/Event/Script/01_00.dat"
    assert batches[0]["context"]["scene"] == "01_00"
