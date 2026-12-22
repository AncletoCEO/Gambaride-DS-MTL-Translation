"""Export the ordered Ganbaride story dialogue for editorial review."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .adt import ADT_MARKER, text_records
from .adt_paginate import fallback_english, find_dialogue_blocks
from .linefill import _glossary_fix
from .mt_bulk import postprocess
from .paz.add import read_member
from .paz.ganbaride import iter_paz_archives
from .rom import Rom
from .scanner import scan_marker_nul

MEMBER_ORDER = ["adt_pg.bin"] + [f"adt_{i:02d}.bin" for i in range(24)]
CHAPTER_TITLES = {
    "adt_pg.bin": "Prologue — Saikyo City / Card Shop",
    "adt_00.bin": "DOLL — Introduction & Tutorials",
    "adt_23.bin": "Extra — Password / Special Decks",
}
CHUNK_SIZE = 150


def _story_members(rom: Rom) -> dict[str, tuple[str, bytes]]:
    found: dict[str, tuple[str, bytes]] = {}
    for rom_file, add_data, members in iter_paz_archives(rom):
        for name in members:
            if name.startswith("adt_") and name.endswith(".bin"):
                found[name] = (rom_file.name, read_member(add_data, name))
    return found


def _extract_pages(
    rom: Rom, cache: dict[str, str]
) -> list[dict[str, object]]:
    prepared = {
        str(key): _glossary_fix(postprocess(str(value)))
        for key, value in cache.items()
    }
    members = _story_members(rom)
    pages: list[dict[str, object]] = []
    page_number = 0
    for member_name in MEMBER_ORDER:
        if member_name not in members:
            continue
        paz_name, data = members[member_name]
        blocks = find_dialogue_blocks(data)
        hits = scan_marker_nul(data, marker=ADT_MARKER)
        records = text_records(data)
        for block in blocks:
            block_hits = sorted(
                (hit for hit in hits if block.start <= hit.file_offset < block.end),
                key=lambda hit: hit.file_offset,
            )
            if block_hits:
                key = " ".join(hit.text for hit in block_hits)
                if key not in prepared:
                    raise KeyError(f"missing translation key for {member_name}@{block.start:#x}")
                english = prepared[key]
                cached = True
            else:
                english = fallback_english(data, block)
                cached = False
            japanese = "".join(
                record.text
                for record in records
                if block.start <= record.file_offset < block.end
            )
            page_number += 1
            pages.append(
                {
                    "id": f"P{page_number:04d}",
                    "member": member_name,
                    "paz": paz_name,
                    "offset": block.start,
                    "speaker": block.speaker_arg,
                    "japanese": japanese,
                    "english": english,
                    "cached": cached,
                    "needs_translation": not english.strip(),
                }
            )
    return pages


def _page_header(page: dict[str, object]) -> str:
    return (
        f"### {page['id']} · {page['member']}@{int(page['offset']):#x}"
        f" · SPK {page['speaker']}"
    )


def _page_block(page: dict[str, object]) -> str:
    english = str(page["english"]).strip()
    if not english:
        english = "[MISSING — translate from JA]"
    return "\n".join(
        (
            _page_header(page),
            f"JA: {page['japanese']}",
            f"EN: {english}",
        )
    )


def _write_chapters(
    out_dir: Path, pages: list[dict[str, object]]
) -> list[dict[str, object]]:
    chapters_dir = out_dir / "chapters"
    chapters_dir.mkdir(parents=True, exist_ok=True)
    chapters: list[dict[str, object]] = []
    for index, member_name in enumerate(MEMBER_ORDER):
        member_pages = [page for page in pages if page["member"] == member_name]
        if not member_pages:
            continue
        title = CHAPTER_TITLES.get(
            member_name, f"Chapter {index:02d} — {member_name}"
        )
        filename = f"{index:02d}_{member_name.removesuffix('.bin')}.md"
        lines = [
            f"# {title}",
            "",
            f"- Member: `{member_name}` (`{member_pages[0]['paz']}`)",
            f"- Order: {index + 1}/{len(MEMBER_ORDER)}",
            f"- Pages: {len(member_pages)}",
            f"- IDs: {member_pages[0]['id']}–{member_pages[-1]['id']}",
            "- Fields: `JA` = original Japanese; `EN` = current machine draft.",
            "",
            "---",
            "",
        ]
        for page in member_pages:
            lines.append(_page_block(page))
            lines.append("")
        path = chapters_dir / filename
        path.write_text("\n".join(lines), encoding="utf-8")
        chapters.append(
            {
                "member": member_name,
                "title": title,
                "file": f"chapters/{filename}",
                "pages": len(member_pages),
                "first_id": member_pages[0]["id"],
                "last_id": member_pages[-1]["id"],
                "first_preview": str(member_pages[0]["english"])[:120],
            }
        )
    return chapters


def _write_chunks(
    out_dir: Path, pages: list[dict[str, object]]
) -> list[dict[str, object]]:
    chunks_dir = out_dir / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    chunks: list[dict[str, object]] = []
    for chunk_index, start in enumerate(range(0, len(pages), CHUNK_SIZE), start=1):
        group = pages[start : start + CHUNK_SIZE]
        filename = f"chunk_{chunk_index:02d}_{group[0]['id']}-{group[-1]['id']}.md"
        lines = [
            f"# Story dialogue chunk {chunk_index:02d}",
            "",
            f"- IDs: {group[0]['id']}–{group[-1]['id']}",
            f"- Pages: {len(group)}",
            "- Fields: `JA` = original Japanese; `EN` = current machine draft.",
            "",
            "---",
            "",
        ]
        for page in group:
            lines.append(_page_block(page))
            lines.append("")
        path = chunks_dir / filename
        path.write_text("\n".join(lines), encoding="utf-8")
        chunks.append(
            {
                "file": f"chunks/{filename}",
                "pages": len(group),
                "first_id": group[0]["id"],
                "last_id": group[-1]["id"],
            }
        )
    return chunks


def export_story(rom_path: Path, cache_path: Path, out_dir: Path) -> dict[str, object]:
    rom = Rom(rom_path)
    cache = json.loads(cache_path.read_text(encoding="utf-8"))
    pages = _extract_pages(rom, cache)
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = out_dir / "story_pages.jsonl"
    with jsonl_path.open("w", encoding="utf-8", newline="\n") as handle:
        for page in pages:
            handle.write(json.dumps(page, ensure_ascii=False) + "\n")
    chapters = _write_chapters(out_dir, pages)
    chunks = _write_chunks(out_dir, pages)
    index_lines = [
        "# Ganbaride story dialogue review export",
        "",
        f"- ROM: `{rom_path.name}`",
        f"- Pages: {len(pages)}",
        f"- Machine-readable data: `story_pages.jsonl`",
        "- Ordering: `adt_pg` prologue, then `adt_00`…`adt_23`; within each member by block offset.",
        "- Each page has a stable ID `P####`; keep it when returning edited English text.",
        f"- Pages with empty current English: {sum(1 for page in pages if page['needs_translation'])} "
        "(marked `[MISSING — translate from JA]`).",
        "",
        "## Chapters",
        "",
    ]
    for chapter in chapters:
        index_lines.append(
            f"- `{chapter['file']}` — {chapter['title']} ({chapter['pages']} pages, "
            f"{chapter['first_id']}–{chapter['last_id']}): {chapter['first_preview']}"
        )
    index_lines += ["", "## Chunks for manual Gemini review", ""]
    for chunk in chunks:
        index_lines.append(
            f"- `{chunk['file']}` — {chunk['pages']} pages ({chunk['first_id']}–{chunk['last_id']})"
        )
    (out_dir / "story_index.md").write_text(
        "\n".join(index_lines) + "\n", encoding="utf-8"
    )
    return {
        "pages": len(pages),
        "chapters": len(chapters),
        "chunks": len(chunks),
        "out_dir": str(out_dir),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", required=True)
    parser.add_argument("--cache", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    summary = export_story(Path(args.rom), Path(args.cache), Path(args.out_dir))
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
