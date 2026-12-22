import json
from pathlib import Path

import pytest

from tools.nds_translate import story_import
from tools.nds_translate.story_import import (
    StoryFormatError,
    load_override,
    load_story_pages,
    parse_story_edited,
    validate_story,
    write_override,
)


def _write_story(path: Path, bodies: list[str]) -> None:
    blocks = []
    for index, body in enumerate(bodies, start=1):
        blocks.append(f"### P{index:04d}\n{body}")
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")


def _write_pages(path: Path, pages: list[dict[str, object]]) -> None:
    path.write_text(
        "\n".join(json.dumps(page, ensure_ascii=False) for page in pages) + "\n",
        encoding="utf-8",
    )


def _pages(bodies: list[str], *, ja: str = "ここは") -> list[dict[str, object]]:
    return [
        {
            "id": f"P{index:04d}",
            "member": "adt_pg.bin",
            "paz": "adt_pg.paz",
            "offset": 0x100 * index,
            "speaker": 1,
            "japanese": ja,
            "english": "old",
            "cached": True,
            "needs_translation": False,
        }
        for index in range(1, len(bodies) + 1)
    ]


def test_parse_story_strict_and_validation(tmp_path, monkeypatch):
    monkeypatch.setattr(story_import, "EXPECTED_PAGES", 2)
    edited_path = tmp_path / "edited.md"
    pages_path = tmp_path / "pages.jsonl"
    bodies = ["First edited line.", "Second edited line."]
    _write_story(edited_path, bodies)
    _write_pages(pages_path, _pages(bodies))
    edited = parse_story_edited(edited_path)
    pages = load_story_pages(pages_path)
    assert list(edited) == ["P0001", "P0002"]
    assert list(pages) == ["P0001", "P0002"]
    supported = set(range(0x20, 0x7F))
    validation = validate_story(edited, pages, supported)
    assert validation.by_offset[("adt_pg.bin", 0x100)] == bodies[0]
    assert validation.by_offset[("adt_pg.bin", 0x200)] == bodies[1]
    assert validation.summary["pages"] == 2
    assert validation.summary["screens"] >= 2
    assert validation.summary["same_ja_editorial_variants"] == 1


def test_story_override_roundtrip_preserves_offset_variants(tmp_path, monkeypatch):
    monkeypatch.setattr(story_import, "EXPECTED_PAGES", 2)
    edited_path = tmp_path / "edited.md"
    pages_path = tmp_path / "pages.jsonl"
    bodies = ["Director, wait!", "Director... what happened?"]
    _write_story(edited_path, bodies)
    _write_pages(pages_path, _pages(bodies, ja="所長"))
    pages = load_story_pages(pages_path)
    supported = set(range(0x20, 0x7F))
    validation = validate_story(parse_story_edited(edited_path), pages, supported)
    out_data = tmp_path / "data"
    result = write_override(
        validation, edited_path, pages_path, out_data
    )
    override_path = Path(result["override"])
    assert override_path.is_file()
    loaded = load_override(override_path, pages, supported)
    assert loaded.by_offset[("adt_pg.bin", 0x100)] == bodies[0]
    assert loaded.by_offset[("adt_pg.bin", 0x200)] == bodies[1]
    assert loaded.by_offset[("adt_pg.bin", 0x100)] != loaded.by_offset[
        ("adt_pg.bin", 0x200)
    ]
    meta = json.loads(Path(result["meta"]).read_text(encoding="utf-8"))
    assert meta["pages"] == 2
    assert "source_edited_sha256" in meta


def test_story_override_backup_is_non_destructive(tmp_path, monkeypatch):
    monkeypatch.setattr(story_import, "EXPECTED_PAGES", 1)
    edited_path = tmp_path / "edited.md"
    pages_path = tmp_path / "pages.jsonl"
    _write_story(edited_path, ["First version."])
    _write_pages(pages_path, _pages(["First version."]))
    pages = load_story_pages(pages_path)
    supported = set(range(0x20, 0x7F))
    validation = validate_story(parse_story_edited(edited_path), pages, supported)
    out_data = tmp_path / "data"
    write_override(validation, edited_path, pages_path, out_data)
    _write_story(edited_path, ["Second version."])
    validation2 = validate_story(
        parse_story_edited(edited_path), pages, supported
    )
    result = write_override(validation2, edited_path, pages_path, out_data)
    backup = Path(result["backup_override"])
    assert backup.is_file()
    old = json.loads(backup.read_text(encoding="utf-8").strip())
    assert old["english"] == "First version."
    current = json.loads(
        Path(result["override"]).read_text(encoding="utf-8").strip()
    )
    assert current["english"] == "Second version."


@pytest.mark.parametrize(
    "content",
    [
        "### P0001\n",
        "### P0001\n\n### P0002\ntext\n",
        "### P0001 text\ntext\n",
        "### P0001\ntext\n### P0002\ntext\n",
        "### P0001\ntext\n\n\n### P0002\ntext\n",
    ],
)
def test_parse_story_rejects_malformed_layout(tmp_path, monkeypatch, content):
    monkeypatch.setattr(story_import, "EXPECTED_PAGES", 2)
    edited_path = tmp_path / "edited.md"
    edited_path.write_text(content, encoding="utf-8")
    with pytest.raises(StoryFormatError):
        parse_story_edited(edited_path)


def test_parse_story_rejects_duplicate_and_missing_ids(tmp_path, monkeypatch):
    monkeypatch.setattr(story_import, "EXPECTED_PAGES", 2)
    edited_path = tmp_path / "edited.md"
    edited_path.write_text(
        "### P0001\nline\n\n### P0001\nother\n", encoding="utf-8"
    )
    with pytest.raises(StoryFormatError, match="duplicate"):
        parse_story_edited(edited_path)
    edited_path.write_text("### P0002\nline\n", encoding="utf-8")
    with pytest.raises(StoryFormatError, match="IDs are not exactly"):
        parse_story_edited(edited_path)
    edited_path.write_text(
        "### P0002\nline\n\n### P0001\nline\n", encoding="utf-8"
    )
    with pytest.raises(StoryFormatError, match="IDs are not exactly"):
        parse_story_edited(edited_path)


def test_bundled_story_override_has_block_layout_metadata():
    path = Path(__file__).resolve().parents[1] / "data/ganbaride/story-edited.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 4884
    required = {
        "id",
        "member",
        "paz",
        "offset",
        "speaker",
        "english",
        "source_sha256",
        "block_end",
        "pure",
        "prefix",
        "preserve_interior",
    }
    for row in rows:
        assert required <= set(row)
        assert row["block_end"] > row["offset"]
        assert isinstance(row["pure"], bool)
        assert isinstance(row["preserve_interior"], bool)
        if row["pure"]:
            assert row["prefix"] == ""
        else:
            assert bytes.fromhex(row["prefix"])
    assert sum(1 for row in rows if not row["pure"]) == 1
    assert sum(1 for row in rows if row["preserve_interior"]) == 17
    meta_path = Path(__file__).resolve().parents[1] / "data/ganbaride/story-edited-meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert sum(meta["member_blocks"].values()) == 4884


def test_validate_rejects_unsupported_character(tmp_path, monkeypatch):
    monkeypatch.setattr(story_import, "EXPECTED_PAGES", 1)
    edited_path = tmp_path / "edited.md"
    pages_path = tmp_path / "pages.jsonl"
    _write_story(edited_path, ["Price: $5"])
    _write_pages(pages_path, _pages(["Price: $5"]))
    supported = set(range(0x20, 0x7F)) - {ord("$")}
    with pytest.raises(StoryFormatError, match="not in the supported ASCII"):
        validate_story(
            parse_story_edited(edited_path),
            load_story_pages(pages_path),
            supported,
        )
