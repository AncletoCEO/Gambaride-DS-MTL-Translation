from __future__ import annotations

from tools.nds_translate.dstproj import (
    dstproj_to_translations,
    read_dstproj,
    write_dstproj,
)
from tools.nds_translate.manifest import tm_key
from tools.nds_translate.translations import Translation


def make_manifest() -> dict[str, object]:
    original = "a\tb\nc\\d"
    return {
        "schema": 1,
        "game": {"title": "TEST", "game_code": "TEST", "path": "fake.nds"},
        "strings": [
            {
                "id": 0,
                "tm_key": tm_key(original),
                "file": "test.dat",
                "file_offset": 1,
                "rom_offset": 2,
                "prefix_offset": 1,
                "byte_len": 32,
                "original": original,
            }
        ],
    }


def test_dstproj_round_trip_escapes(tmp_path) -> None:
    manifest = make_manifest()
    original = manifest["strings"][0]["original"]
    translations = [
        Translation(id=0, tm_key=tm_key(original), translation="a\\tb", status="reviewed")
    ]
    target = tmp_path / "review.dstproj"
    written = write_dstproj(target, manifest, translations, glossary={"日本": "Japan"})
    assert written == [target]

    project = read_dstproj(target)
    assert project["meta"]["dst_lang"] == "English"
    assert project["glossary"] == [("日本", "Japan")]
    assert project["rows"][0]["original"] == original
    assert project["rows"][0]["translation"] == "a\\tb"
    assert project["rows"][0]["status"] == 3


def test_dstproj_to_translations() -> None:
    manifest = make_manifest()
    original = manifest["strings"][0]["original"]
    project = {
        "rows": [
            {
                "offset": 2,
                "length": 32,
                "status": 2,
                "original": original,
                "translation": "hello",
            }
        ]
    }
    translations = dstproj_to_translations(manifest, project)
    assert translations[0].id == 0
    assert translations[0].translation == "hello"
    assert translations[0].status == "draft"


def test_dstproj_chunking(tmp_path) -> None:
    manifest = make_manifest()
    manifest["strings"] = manifest["strings"] * 3
    for index, entry in enumerate(manifest["strings"]):
        entry["id"] = index
    written = write_dstproj(tmp_path / "review.dstproj", manifest, [], max_strings=2)
    assert len(written) == 2
    assert written[0].name == "review-01.dstproj"
