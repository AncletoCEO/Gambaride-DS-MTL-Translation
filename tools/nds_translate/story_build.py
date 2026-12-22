"""Build the full editorial story ROM for all 25 Ganbaride ADT members."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from .adt import collect_all_targets, parse_strict_instructions, text_records
from .adt_paginate import (
    build_compiled_blocks,
    canonical_ws,
    find_dialogue_blocks,
    impure_opcodes,
    paginate_english,
    patch_adt_with_trampolines,
)
from .paz.add import read_member
from .paz.ganbaride import iter_paz_archives
from .rom import Rom
from .spikes import _finish_rom, _replace_paz_members
from .story_import import (
    EXPECTED_PAGES,
    EXPECTED_SCREENS,
    MEMBER_ORDER,
    load_override,
    load_story_pages,
    supported_ascii_codes,
)

MAX_ROM_SIZE = 134_217_728


def _members(rom: Rom) -> dict[str, tuple[str, bytes]]:
    found: dict[str, tuple[str, bytes]] = {}
    for rom_file, add_data, members in iter_paz_archives(rom):
        for member in members:
            if member.startswith("adt_") and member.endswith(".bin"):
                found[member] = (rom_file.name, read_member(add_data, member))
    return found


def _validate_jumps(
    new_member: bytes,
    replacements: dict[tuple[int, int], bytes],
) -> None:
    for (start, end), code in replacements.items():
        jump = new_member[start : start + 8]
        if jump[:4] != b"\x03\x00\xfe\xfe":
            raise ValueError(f"missing trampoline jump at {start:#x}")
        delta = int.from_bytes(jump[4:8], "little", signed=True)
        target = start + 4 + delta
        if target < 0 or target + len(code) > len(new_member):
            raise ValueError(f"trampoline target out of range at {start:#x}")
        if new_member[target : target + len(code)] != code:
            raise ValueError(f"trampoline pool mismatch at {start:#x}")
        return_offset = target + len(code)
        ret = new_member[return_offset : return_offset + 8]
        if ret[:4] != b"\x03\x00\xfe\xfe":
            raise ValueError(f"missing return jump at {return_offset:#x}")
        ret_delta = int.from_bytes(ret[4:8], "little", signed=True)
        if return_offset + 4 + ret_delta != end:
            raise ValueError(f"bad return jump for block {start:#x}")


def build_member(
    member_name: str,
    paz_name: str,
    original_data: bytes,
    base_data: bytes,
    validation,
    supported_ascii: set[int],
) -> tuple[bytes, dict[str, object]]:
    original_blocks = find_dialogue_blocks(original_data)
    base_blocks = find_dialogue_blocks(base_data)
    if [(block.start, block.end, block.speaker_arg) for block in original_blocks] != [
        (block.start, block.end, block.speaker_arg) for block in base_blocks
    ]:
        raise ValueError(f"{member_name}: dialogue block layout differs in base ROM")
    expected_pages = sum(
        1 for page in validation.pages.values() if page.member == member_name
    )
    if len(original_blocks) != expected_pages:
        raise ValueError(
            f"{member_name}: {len(original_blocks)} blocks vs {expected_pages} pages"
        )
    skipped: list[dict[str, object]] = []
    compiled = build_compiled_blocks(
        original_data,
        member_name=member_name,
        english_by_offset=validation.by_offset,
        impure_policy="preserve_prefix",
        skipped_out=skipped,
    )
    if skipped:
        raise ValueError(f"{member_name}: unexpected skipped blocks: {skipped}")
    if len(compiled) != len(original_blocks):
        raise ValueError(f"{member_name}: not all blocks compiled")
    instructions = parse_strict_instructions(original_data)
    targets = collect_all_targets(original_data, instructions)
    interior_blocks: list[dict[str, object]] = []
    mixed_blocks: list[dict[str, object]] = []
    screens_total = 0
    lines_total = 0
    for item in compiled:
        checked_english = validation.by_offset[(member_name, item.block.start)]
        if item.english != checked_english:
            raise ValueError(f"{member_name}@{item.block.start:#x}: override mismatch")
        screens = paginate_english(item.english)
        screens_total += len(screens)
        for screen in screens:
            if len(screen) > 2:
                raise ValueError(f"{member_name}@{item.block.start:#x}: >2 lines")
            for line in screen:
                if len(line) > 15:
                    raise ValueError(f"{member_name}@{item.block.start:#x}: >15 cells")
                lines_total += 1
        for record in text_records(item.code):
            for char in record.text:
                if ord(char) not in supported_ascii:
                    raise ValueError(
                        f"{member_name}@{item.block.start:#x}: missing glyph {char!r}"
                    )
        reconstructed = " ".join(record.text for record in text_records(item.code))
        if canonical_ws(reconstructed) != canonical_ws(item.english):
            raise ValueError(
                f"{member_name}@{item.block.start:#x}: canonical mismatch"
            )
        if not item.block.pure:
            page = validation.page_by_offset[(member_name, item.block.start)]
            mixed_blocks.append(
                {
                    "member": member_name,
                    "paz": paz_name,
                    "offset": item.block.start,
                    "end": item.block.end,
                    "speaker": item.block.speaker_arg,
                    "page_id": page.id,
                    "opcodes": list(impure_opcodes(item.block)),
                    "policy": "preserve_prefix",
                }
            )
        interior = sorted(
            target for target in targets if item.block.start < target < item.block.end
        )
        if interior:
            interior_blocks.append(
                {
                    "offset": item.block.start,
                    "end": item.block.end,
                    "targets": interior,
                }
            )
    replacements = {
        (item.block.start, item.block.end): item.code for item in compiled
    }
    new_member = patch_adt_with_trampolines(
        base_data, replacements, preserve_interior=True, reclaim=True
    )
    _validate_jumps(new_member, replacements)
    report: dict[str, object] = {
        "paz": paz_name,
        "blocks": len(original_blocks),
        "compiled": len(compiled),
        "skipped_impure": len(skipped),
        "screens": screens_total,
        "lines": lines_total,
        "original_bytes": len(original_data),
        "base_bytes": len(base_data),
        "expanded_bytes": len(new_member),
        "interior_target_blocks": len(interior_blocks),
        "interior_target_details": interior_blocks,
        "mixed_blocks": mixed_blocks,
    }
    return new_member, report


def build_story_rom(
    base_rom_path: Path,
    original_rom_path: Path,
    pages_path: Path,
    override_path: Path,
    out_path: Path,
    report_path: Path,
) -> dict[str, object]:
    base_rom = Rom(base_rom_path)
    original_rom = Rom(original_rom_path)
    pages = load_story_pages(pages_path)
    supported_ascii = supported_ascii_codes(base_rom)
    validation = load_override(override_path, pages, supported_ascii)
    base_members = _members(base_rom)
    original_members = _members(original_rom)
    raw = bytearray(base_rom.raw)
    member_reports: dict[str, dict[str, object]] = {}
    mixed_blocks: list[dict[str, object]] = []
    interior_blocks: list[dict[str, object]] = []
    total_blocks = 0
    total_compiled = 0
    total_screens = 0
    total_lines = 0
    for member_name in MEMBER_ORDER:
        if member_name not in original_members or member_name not in base_members:
            raise ValueError(f"missing ADT member {member_name} in one of the ROMs")
        original_paz, original_data = original_members[member_name]
        base_paz, base_data = base_members[member_name]
        if original_paz != base_paz:
            raise ValueError(f"{member_name}: PAZ mismatch {original_paz} vs {base_paz}")
        new_member, report = build_member(
            member_name,
            base_paz,
            original_data,
            base_data,
            validation,
            supported_ascii,
        )
        member_reports[member_name] = report
        total_blocks += int(report["blocks"])
        total_compiled += int(report["compiled"])
        total_screens += int(report["screens"])
        total_lines += int(report["lines"])
        mixed_blocks.extend(report["mixed_blocks"])  # type: ignore[arg-type]
        interior_blocks.extend(
            {"member": member_name, **item}
            for item in report["interior_target_details"]  # type: ignore[union-attr]
        )

        def edit(_current: bytes, new_member: bytes = new_member) -> bytes:
            return new_member

        _replace_paz_members(
            raw, base_rom, base_paz, {member_name: edit}, compact=True
        )
        if len(raw) > MAX_ROM_SIZE:
            raise ValueError(
                f"ROM exceeds 128 MB after {member_name}: {len(raw)} bytes"
            )
    if total_blocks != EXPECTED_PAGES:
        raise ValueError(f"processed {total_blocks} blocks, expected {EXPECTED_PAGES}")
    if total_compiled != EXPECTED_PAGES:
        raise ValueError(f"compiled {total_compiled} blocks, expected {EXPECTED_PAGES}")
    if total_screens != EXPECTED_SCREENS:
        raise ValueError(f"total screens {total_screens} != expected {EXPECTED_SCREENS}")
    if len(raw) > MAX_ROM_SIZE:
        raise ValueError(f"ROM exceeds 128 MB: {len(raw)} bytes")
    _finish_rom(raw, False, out_path)
    if out_path.stat().st_size > MAX_ROM_SIZE:
        raise ValueError(f"written ROM exceeds 128 MB: {out_path.stat().st_size}")
    sav = base_rom_path.with_suffix(".sav")
    if sav.is_file():
        shutil.copyfile(sav, out_path.with_suffix(".sav"))
    final_rom = Rom(out_path)
    for member_name, report in member_reports.items():
        paz_name = str(report["paz"])
        rom_file = final_rom.file_by_name(paz_name)
        report["final_paz_bytes"] = rom_file.size
    output_bytes = out_path.read_bytes()
    report = {
        "base_rom": str(base_rom_path),
        "original_rom": str(original_rom_path),
        "pages_source": str(pages_path),
        "override_source": str(override_path),
        "blocks_processed": total_blocks,
        "blocks_compiled": total_compiled,
        "blocks_impure_preserved_prefix": len(mixed_blocks),
        "blocks_skipped_impure": 0,
        "screens": total_screens,
        "lines": total_lines,
        "overflows": 0,
        "missing_glyphs": 0,
        "interior_target_blocks_preserved": len(interior_blocks),
        "mixed_blocks": mixed_blocks,
        "interior_target_blocks": interior_blocks,
        "members": member_reports,
        "rom_size": len(output_bytes),
        "rom_sha1": hashlib.sha1(output_bytes).hexdigest(),
        "rom_capacity": output_bytes[0x14],
        "supported_ascii_codes": len(supported_ascii),
        "validation_summary": validation.summary,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-rom", required=True)
    parser.add_argument("--original-rom", required=True)
    parser.add_argument("--pages", required=True)
    parser.add_argument("--override", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    report = build_story_rom(
        Path(args.base_rom),
        Path(args.original_rom),
        Path(args.pages),
        Path(args.override),
        Path(args.out),
        Path(args.report),
    )
    print(
        json.dumps(
            {
                "rom": args.out,
                "rom_size": report["rom_size"],
                "rom_sha1": report["rom_sha1"],
                "blocks_processed": report["blocks_processed"],
                "blocks_compiled": report["blocks_compiled"],
                "blocks_impure_preserved_prefix": report[
                    "blocks_impure_preserved_prefix"
                ],
                "screens": report["screens"],
                "lines": report["lines"],
                "mixed_blocks": report["mixed_blocks"],
                "interior_target_blocks_preserved": report[
                    "interior_target_blocks_preserved"
                ],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
