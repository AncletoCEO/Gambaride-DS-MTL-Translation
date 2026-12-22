"""Build the Phase 2 trompoline/pagination spike ROM.

Applies ``compile_dialogue_block`` + ``patch_adt_with_trampolines`` to the
translated ``adt_pg.bin`` and ``adt_00.bin`` members and writes
``spike-phase2.nds`` in the requested output directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from .adt import text_records
from .adt_paginate import (
    MAX_CELLS_PER_LINE,
    build_compiled_blocks,
    canonical_ws,
    find_dialogue_blocks,
    paginate_english,
    patch_adt_with_trampolines,
)
from .font import load_font
from .linefill import _glossary_fix
from .mt_bulk import postprocess
from .paz.add import read_member
from .paz.lzs import decompress
from .rom import Rom
from .spikes import _finish_rom, _replace_paz_members

TARGET_MEMBERS = (
    ("adt_pg.paz", "adt_pg.bin"),
    ("adt_00.paz", "adt_00.bin"),
)


def _supported_ascii(rom: Rom) -> set[int]:
    font = load_font(rom)
    return {
        ord(char)
        for char in font.chars
        if len(char) == 1 and 0x20 <= ord(char) <= 0x7E
    }


def _original_member(original_rom: Rom, paz_name: str, member_name: str) -> bytes:
    rom_file = original_rom.file_by_name(paz_name)
    add_data = decompress(original_rom.raw[rom_file.start : rom_file.end])
    return read_member(add_data, member_name)


def _build_member(
    data: bytes,
    original_data: bytes,
    prepared_cache: dict[str, str],
    supported_ascii: set[int],
) -> tuple[bytes, dict[str, object]]:
    blocks = find_dialogue_blocks(original_data)
    compiled = build_compiled_blocks(original_data, prepared_cache)
    translated_blocks = find_dialogue_blocks(data)
    if [(b.start, b.end) for b in translated_blocks] != [
        (b.start, b.end) for b in blocks
    ]:
        raise ValueError("dialogue block offsets changed in translated member")
    screens_total = 0
    lines_total = 0
    for item in compiled:
        screens = paginate_english(item.english)
        screens_total += len(screens)
        for screen in screens:
            if len(screen) > 2:
                raise ValueError("more than two lines in a screen")
            for line in screen:
                if len(line) > MAX_CELLS_PER_LINE:
                    raise ValueError(f"line exceeds width: {line!r}")
                lines_total += 1
        for record in text_records(item.code):
            for char in record.text:
                if ord(char) not in supported_ascii:
                    raise ValueError(
                        f"glyph for {char!r} is missing from the ASCII font table"
                    )
        if canonical_ws(
            " ".join(record.text for record in text_records(item.code))
        ) != canonical_ws(item.english):
            raise ValueError(f"text mismatch at {item.block.start:#x}")
    replacements = {
        (item.block.start, item.block.end): item.code for item in compiled
    }
    new_member = patch_adt_with_trampolines(
        data, replacements, preserve_interior=True
    )
    for (start, end), code in replacements.items():
        jump = new_member[start : start + 8]
        if jump[:4] != b"\x03\x00\xfe\xfe":
            raise ValueError(f"missing trampoline jump at {start:#x}")
        delta = int.from_bytes(jump[4:8], "little", signed=True)
        target = start + 4 + delta
        if new_member[target : target + len(code)] != code:
            raise ValueError(f"trampoline pool mismatch at {start:#x}")
        return_offset = target + len(code)
        ret = new_member[return_offset : return_offset + 8]
        if ret[:4] != b"\x03\x00\xfe\xfe":
            raise ValueError(f"missing return jump at {return_offset:#x}")
        ret_delta = int.from_bytes(ret[4:8], "little", signed=True)
        if return_offset + 4 + ret_delta != end:
            raise ValueError(f"bad return jump for block {start:#x}")
    report: dict[str, object] = {
        "blocks": len(compiled),
        "screens": screens_total,
        "lines": lines_total,
        "original_bytes": len(original_data),
        "translated_bytes": len(data),
        "expanded_bytes": len(new_member),
    }
    return new_member, report


def build_phase2_spike(
    source: Path,
    original_rom_path: Path,
    out_dir: Path,
    cache_path: Path | None = None,
) -> Path:
    rom = Rom(source)
    original_rom = Rom(original_rom_path)
    raw = bytearray(rom.raw)
    if cache_path is None:
        cache_path = source.parent / "mt_cache.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8"))
    prepared = {
        str(key): _glossary_fix(postprocess(str(value)))
        for key, value in cache.items()
    }
    supported_ascii = _supported_ascii(rom)
    reports: dict[str, object] = {}
    appended = False
    for paz_name, member_name in TARGET_MEMBERS:
        original_member = _original_member(original_rom, paz_name, member_name)

        def edit(
            member_data: bytes,
            member_name: str = member_name,
            original_member: bytes = original_member,
        ) -> bytes:
            new_member, report = _build_member(
                member_data,
                original_member,
                prepared,
                supported_ascii,
            )
            reports[member_name] = report
            return new_member

        appended |= _replace_paz_members(
            raw, rom, paz_name, {member_name: edit}
        )
    out_path = out_dir / "spike-phase2.nds"
    _finish_rom(raw, appended, out_path)
    sav = source.with_suffix(".sav")
    if sav.is_file():
        shutil.copyfile(sav, out_path.with_suffix(".sav"))
    report_path = out_dir / "phase2-report.json"
    report_path.write_text(
        json.dumps(reports, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    data = out_path.read_bytes()
    print(f"Output: {out_path} ({len(data)} bytes)")
    print(f"SHA-1:  {hashlib.sha1(data).hexdigest()}")
    for member_name, report in reports.items():
        print(f"{member_name}: {report}")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", required=True, help="translated ROM input")
    parser.add_argument(
        "--original-rom", required=True, help="original Japanese ROM for dialogue keys"
    )
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--cache", default=None)
    args = parser.parse_args()
    build_phase2_spike(
        Path(args.rom),
        Path(args.original_rom),
        Path(args.out_dir),
        Path(args.cache) if args.cache else None,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
