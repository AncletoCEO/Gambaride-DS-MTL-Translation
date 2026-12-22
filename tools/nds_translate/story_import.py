"""Import and validate the edited Ganbaride story dialogue.

The edited Markdown file is strictly machine-parseable::

    ### P0001
    English text in one line

    ### P0002
    ...

This module validates it 1:1 against ``story_pages.jsonl`` and the real ASCII
glyph table of ``adv_font.bin``, then exposes a stable ``(member, offset)``
override and writes it to a versionable JSONL file under ``data/ganbaride``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .adt import (
    collect_all_targets,
    parse_strict_instructions,
    text_records,
)
from .adt_paginate import (
    block_layout,
    compile_dialogue_block,
    find_dialogue_blocks,
    impure_opcodes,
    non_dialogue_instructions,
    paginate_english,
    canonical_ws,
)
from .font import load_font
from .paz.add import read_member
from .paz.ganbaride import iter_paz_archives
from .rom import Rom

EXPECTED_PAGES = 4884
EXPECTED_SCREENS = 12277
MEMBER_ORDER = ["adt_pg.bin"] + [f"adt_{i:02d}.bin" for i in range(24)]
HEADER_RE = re.compile(r"^### (P\d{4})$")


class StoryFormatError(ValueError):
    """Invalid story review file or metadata."""


@dataclass(frozen=True)
class StoryPage:
    id: str
    member: str
    paz: str
    offset: int
    speaker: int
    japanese: str
    english: str
    cached: bool
    needs_translation: bool


@dataclass(frozen=True)
class StoryValidation:
    edited: dict[str, str]
    pages: dict[str, StoryPage]
    by_offset: dict[tuple[str, int], str]
    page_by_offset: dict[tuple[str, int], StoryPage]
    summary: dict[str, object]


def expected_ids() -> list[str]:
    return [f"P{i:04d}" for i in range(1, EXPECTED_PAGES + 1)]


def parse_story_edited(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines:
        raise StoryFormatError(f"{path}: empty story file")
    edited: dict[str, str] = {}
    order: list[str] = []
    index = 0
    while index < len(lines):
        line_number = index + 1
        header = lines[index]
        match = HEADER_RE.fullmatch(header)
        if match is None:
            raise StoryFormatError(
                f"{path}:{line_number}: expected '### P####', got {header!r}"
            )
        page_id = match.group(1)
        if page_id in edited:
            raise StoryFormatError(f"{path}:{line_number}: duplicate page {page_id}")
        index += 1
        if index >= len(lines):
            raise StoryFormatError(f"{path}:{line_number}: missing text for {page_id}")
        body = lines[index]
        if not body.strip():
            raise StoryFormatError(
                f"{path}:{index + 1}: empty text for {page_id}"
            )
        if body != body.strip():
            raise StoryFormatError(
                f"{path}:{index + 1}: leading/trailing whitespace in {page_id}"
            )
        if "\t" in body:
            raise StoryFormatError(f"{path}:{index + 1}: tab in {page_id}")
        if any(ord(char) < 0x20 for char in body):
            raise StoryFormatError(
                f"{path}:{index + 1}: control character in {page_id}"
            )
        edited[page_id] = body
        order.append(page_id)
        index += 1
        if index < len(lines):
            if lines[index] != "":
                raise StoryFormatError(
                    f"{path}:{index + 1}: expected blank line after {page_id}"
                )
            index += 1
            if index < len(lines) and lines[index] == "":
                raise StoryFormatError(
                    f"{path}:{index + 1}: unexpected extra blank line"
                )
    expected = expected_ids()
    if order != expected:
        missing = [page for page in expected if page not in edited]
        extra = [page for page in order if page not in expected]
        raise StoryFormatError(
            f"{path}: IDs are not exactly P0001..P{EXPECTED_PAGES:04d} in order; "
            f"missing={missing[:5]} extra={extra[:5]} count={len(order)}"
        )
    return edited


def load_story_pages(path: Path) -> dict[str, StoryPage]:
    pages: dict[str, StoryPage] = {}
    order: list[str] = []
    offsets: set[tuple[str, int]] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            raise StoryFormatError(f"{path}:{line_number}: blank JSONL line")
        try:
            data = json.loads(line)
        except json.JSONDecodeError as exc:
            raise StoryFormatError(f"{path}:{line_number}: invalid JSON") from exc
        for field in (
            "id",
            "member",
            "paz",
            "offset",
            "speaker",
            "japanese",
            "english",
            "cached",
            "needs_translation",
        ):
            if field not in data:
                raise StoryFormatError(
                    f"{path}:{line_number}: missing field {field!r}"
                )
        page = StoryPage(
            id=str(data["id"]),
            member=str(data["member"]),
            paz=str(data["paz"]),
            offset=int(data["offset"]),
            speaker=int(data["speaker"]),
            japanese=str(data["japanese"]),
            english=str(data["english"]),
            cached=bool(data["cached"]),
            needs_translation=bool(data["needs_translation"]),
        )
        if page.id in pages:
            raise StoryFormatError(f"{path}:{line_number}: duplicate page {page.id}")
        key = (page.member, page.offset)
        if key in offsets:
            raise StoryFormatError(
                f"{path}:{line_number}: duplicate offset {page.member}@{page.offset:#x}"
            )
        offsets.add(key)
        pages[page.id] = page
        order.append(page.id)
    expected = expected_ids()
    if order != expected:
        raise StoryFormatError(
            f"{path}: pages JSONL IDs are not exactly P0001..P{EXPECTED_PAGES:04d} in order"
        )
    for page in pages.values():
        if page.member not in MEMBER_ORDER:
            raise StoryFormatError(f"{path}: unknown member {page.member!r} in {page.id}")
    return pages


def supported_ascii_codes(rom: Rom) -> set[int]:
    font = load_font(rom)
    return {
        ord(char)
        for char in font.chars
        if len(char) == 1 and 0x20 <= ord(char) <= 0x7E
    }


def validate_story(
    edited: dict[str, str],
    pages: dict[str, StoryPage],
    supported_ascii: set[int],
) -> StoryValidation:
    expected = expected_ids()
    if list(edited) != expected:
        raise StoryFormatError("edited story IDs do not match P0001..P4884 order")
    if list(pages) != expected:
        raise StoryFormatError("pages JSONL IDs do not match P0001..P4884 order")
    by_offset: dict[tuple[str, int], str] = {}
    page_by_offset: dict[tuple[str, int], StoryPage] = {}
    screens_total = 0
    lines_total = 0
    chars_total = 0
    for page_id in expected:
        page = pages[page_id]
        english = edited[page_id]
        chars_total += len(english)
        for char in english:
            if ord(char) not in supported_ascii:
                raise StoryFormatError(
                    f"{page_id}: character {char!r} (U+{ord(char):04X}) "
                    "is not in the supported ASCII glyph table"
                )
        try:
            screens = paginate_english(english)
            for screen in screens:
                if len(screen) > 2:
                    raise StoryFormatError(f"{page_id}: more than 2 lines per screen")
                for line in screen:
                    if len(line) > 15:
                        raise StoryFormatError(f"{page_id}: line longer than 15 cells")
            code = compile_dialogue_block(page.speaker, english)
            instructions = parse_strict_instructions(code)
            if instructions[0].opcode != 0x6001 or instructions[-1].opcode != 0x6001:
                raise StoryFormatError(f"{page_id}: invalid compiled block boundaries")
        except (ValueError, KeyError) as exc:
            raise StoryFormatError(f"{page_id}: cannot paginate/compile: {exc}") from exc
        reconstructed = " ".join(record.text for record in text_records(code))
        if canonical_ws(reconstructed) != canonical_ws(english):
            raise StoryFormatError(f"{page_id}: canonical roundtrip mismatch")
        screens_total += len(screens)
        lines_total += sum(len(screen) for screen in screens)
        key = (page.member, page.offset)
        by_offset[key] = english
        page_by_offset[key] = page
    ja_variants: dict[str, set[str]] = {}
    for page in pages.values():
        ja_variants.setdefault(page.japanese, set()).add(edited[page.id])
    variant_count = sum(1 for values in ja_variants.values() if len(values) > 1)
    summary: dict[str, object] = {
        "pages": len(edited),
        "screens": screens_total,
        "lines": lines_total,
        "chars": chars_total,
        "same_ja_editorial_variants": variant_count,
        "supported_ascii": len(supported_ascii),
        "expected_screens": EXPECTED_SCREENS,
        "screens_match_expected": screens_total == EXPECTED_SCREENS,
    }
    return StoryValidation(edited, pages, by_offset, page_by_offset, summary)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _backup_if_changed(path: Path, content: str) -> Path | None:
    if not path.is_file():
        return None
    if path.read_text(encoding="utf-8") == content:
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = path.with_name(f"{path.name}.bak-{stamp}")
    counter = 1
    while backup.exists():
        backup = path.with_name(f"{path.name}.bak-{stamp}-{counter}")
        counter += 1
    shutil.copy2(path, backup)
    return backup


def rom_block_layout(rom: Rom) -> dict[tuple[str, int], dict[str, object]]:
    layout: dict[tuple[str, int], dict[str, object]] = {}
    for _rom_file, add_data, members in iter_paz_archives(rom):
        for member_name in sorted(members):
            if not (member_name.startswith("adt_") and member_name.endswith(".bin")):
                continue
            data = read_member(add_data, member_name)
            for entry in block_layout(data):
                key = (member_name, int(entry["offset"]))
                if key in layout:
                    raise StoryFormatError(f"duplicate block {member_name}@{key[1]:#x}")
                layout[key] = entry
    return layout


def write_override(
    validation: StoryValidation,
    edited_path: Path,
    pages_path: Path,
    out_data: Path,
    layout: dict[tuple[str, int], dict[str, object]] | None = None,
) -> dict[str, object]:
    out_data.mkdir(parents=True, exist_ok=True)
    source_sha = _sha256_file(edited_path)
    pages_sha = _sha256_file(pages_path)
    lines = []
    for page_id in expected_ids():
        page = validation.pages[page_id]
        entry: dict[str, object] = {
            "id": page_id,
            "member": page.member,
            "paz": page.paz,
            "offset": page.offset,
            "speaker": page.speaker,
            "english": validation.edited[page_id],
            "source_sha256": source_sha,
        }
        if layout is not None:
            key = (page.member, page.offset)
            block = layout.get(key)
            if block is None:
                raise StoryFormatError(
                    f"{page_id}: no dialogue block at {page.member}@{page.offset:#x}"
                )
            if int(block["speaker"]) != page.speaker:
                raise StoryFormatError(
                    f"{page_id}: speaker mismatch at {page.member}@{page.offset:#x}"
                )
            entry["block_end"] = int(block["end"])
            entry["pure"] = bool(block["pure"])
            entry["prefix"] = str(block["prefix"])
            entry["preserve_interior"] = bool(block["preserve_interior"])
        lines.append(json.dumps(entry, ensure_ascii=False))
    if layout is not None:
        override_keys = set(validation.by_offset)
        extra = sorted(set(layout) - override_keys)
        if extra:
            raise StoryFormatError(
                f"unmapped dialogue blocks: {len(extra)} (first {extra[0]})"
            )
    member_blocks: dict[str, int] = {}
    for page in validation.pages.values():
        member_blocks[page.member] = member_blocks.get(page.member, 0) + 1
    if layout is not None:
        layout_blocks: dict[str, int] = {}
        for member_name, _offset in layout:
            layout_blocks[member_name] = layout_blocks.get(member_name, 0) + 1
        if layout_blocks != member_blocks:
            raise StoryFormatError("block counts differ from page counts")
    override_path = out_data / "story-edited.jsonl"
    override_text = "\n".join(lines) + "\n"
    meta_path = out_data / "story-edited-meta.json"
    meta = {
        "source_edited": edited_path.name,
        "source_edited_sha256": source_sha,
        "source_pages": pages_path.name,
        "source_pages_sha256": pages_sha,
        "expected_pages": EXPECTED_PAGES,
        "expected_screens": EXPECTED_SCREENS,
        "member_blocks": dict(sorted(member_blocks.items())),
        **validation.summary,
    }
    meta_text = json.dumps(meta, indent=2, sort_keys=True) + "\n"
    backup_override = _backup_if_changed(override_path, override_text)
    backup_meta = _backup_if_changed(meta_path, meta_text)
    _atomic_write(override_path, override_text)
    _atomic_write(meta_path, meta_text)
    return {
        "override": str(override_path),
        "meta": str(meta_path),
        "backup_override": str(backup_override) if backup_override else None,
        "backup_meta": str(backup_meta) if backup_meta else None,
        "summary": validation.summary,
    }


def load_override(
    override_path: Path,
    pages: dict[str, StoryPage],
    supported_ascii: set[int],
) -> StoryValidation:
    by_offset: dict[tuple[str, int], str] = {}
    edited: dict[str, str] = {}
    order: list[str] = []
    for line_number, line in enumerate(
        override_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            raise StoryFormatError(f"{override_path}:{line_number}: blank line")
        data = json.loads(line)
        for field in ("id", "member", "paz", "offset", "speaker", "english", "source_sha256"):
            if field not in data:
                raise StoryFormatError(
                    f"{override_path}:{line_number}: missing {field!r}"
                )
        page_id = str(data["id"])
        page = pages.get(page_id)
        if page is None:
            raise StoryFormatError(f"{override_path}:{line_number}: unknown {page_id}")
        for field in ("member", "paz", "offset", "speaker"):
            if data[field] != getattr(page, field):
                raise StoryFormatError(
                    f"{override_path}:{line_number}: {field} mismatch for {page_id}"
                )
        english = str(data["english"])
        for char in english:
            if ord(char) not in supported_ascii:
                raise StoryFormatError(
                    f"{page_id}: unsupported glyph {char!r}"
                )
        key = (page.member, page.offset)
        if key in by_offset:
            raise StoryFormatError(f"{override_path}: duplicate off-key {key}")
        by_offset[key] = english
        edited[page_id] = english
        order.append(page_id)
    expected = expected_ids()
    if order != expected:
        raise StoryFormatError(
            f"{override_path}: override IDs are not P0001..P{EXPECTED_PAGES:04d} in order"
        )
    validation = validate_story(edited, pages, supported_ascii)
    if validation.by_offset != by_offset:
        raise StoryFormatError(f"{override_path}: offset map mismatch")
    return validation


def inspect_blocks(rom: Rom, pages: dict[str, StoryPage] | None = None) -> dict[str, object]:
    page_by_offset = {}
    if pages:
        page_by_offset = {(page.member, page.offset): page for page in pages.values()}
    members: dict[str, object] = {}
    impure: list[dict[str, object]] = []
    total_blocks = 0
    for rom_file, add_data, members_in_paz in iter_paz_archives(rom):
        for member_name in sorted(members_in_paz):
            if not (member_name.startswith("adt_") and member_name.endswith(".bin")):
                continue
            data = read_member(add_data, member_name)
            instructions = parse_strict_instructions(data)
            targets = collect_all_targets(data, instructions)
            blocks = find_dialogue_blocks(data)
            pure = sum(1 for block in blocks if block.pure)
            impure_blocks = [block for block in blocks if not block.pure]
            total_blocks += len(blocks)
            members[member_name] = {
                "paz": rom_file.name,
                "blocks": len(blocks),
                "pure": pure,
                "impure": len(impure_blocks),
            }
            for block in impure_blocks:
                inner = []
                for instruction in block.inner:
                    entry: dict[str, object] = {
                        "offset": instruction.offset,
                        "opcode": instruction.opcode,
                        "size": instruction.size,
                    }
                    if instruction.opcode == 0x6001:
                        entry["args"] = list(
                            struct.unpack_from("<II", data, instruction.offset + 4)
                        )
                    elif instruction.opcode == 0x6000:
                        raw = data[instruction.offset + 4 : instruction.offset + instruction.size]
                        entry["text"] = raw.split(b"\x00", 1)[0].decode(
                            "shift_jis", "replace"
                        )
                    elif instruction.size >= 12:
                        count = (instruction.size - 4) // 4
                        entry["operands"] = list(
                            struct.unpack_from(
                                "<" + "I" * count, data, instruction.offset + 4
                            )
                        )
                    inner.append(entry)
                page = page_by_offset.get((member_name, block.start))
                impure.append(
                    {
                        "member": member_name,
                        "paz": rom_file.name,
                        "start": block.start,
                        "end": block.end,
                        "speaker": block.speaker_arg,
                        "opcodes": list(impure_opcodes(block)),
                        "non_dialogue_instructions": [
                            {
                                "offset": instruction.offset,
                                "opcode": instruction.opcode,
                                "size": instruction.size,
                            }
                            for instruction in non_dialogue_instructions(block)
                        ],
                        "instructions": inner,
                        "interior_targets": sorted(
                            target
                            for target in targets
                            if block.start < target < block.end
                        ),
                        "page": {
                            "id": page.id,
                            "japanese": page.japanese,
                            "english": page.english,
                        }
                        if page
                        else None,
                    }
                )
    return {
        "total_blocks": total_blocks,
        "pure_blocks": total_blocks - len(impure),
        "impure_blocks": len(impure),
        "members": members,
        "impure": impure,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    inspect_parser = sub.add_parser("inspect-blocks")
    inspect_parser.add_argument("--rom", required=True)
    inspect_parser.add_argument("--pages", default=None)

    validate_parser = sub.add_parser("validate")
    validate_parser.add_argument("--edited", required=True)
    validate_parser.add_argument("--pages", required=True)
    validate_parser.add_argument("--rom", required=True)

    write_parser = sub.add_parser("write")
    write_parser.add_argument("--edited", required=True)
    write_parser.add_argument("--pages", required=True)
    write_parser.add_argument("--rom", required=True)
    write_parser.add_argument("--out-data", required=True)

    args = parser.parse_args()
    if args.command == "inspect-blocks":
        rom = Rom(args.rom)
        pages = load_story_pages(Path(args.pages)) if args.pages else None
        result = inspect_blocks(rom, pages)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    pages = load_story_pages(Path(args.pages))
    rom = Rom(args.rom)
    supported_ascii = supported_ascii_codes(rom)
    edited = parse_story_edited(Path(args.edited))
    validation = validate_story(edited, pages, supported_ascii)
    if args.command == "validate":
        print(json.dumps(validation.summary, indent=2, sort_keys=True))
        return 0
    result = write_override(
        validation,
        Path(args.edited),
        Path(args.pages),
        Path(args.out_data),
        layout=rom_block_layout(rom),
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
