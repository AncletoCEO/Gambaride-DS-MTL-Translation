"""Generate isolated spike ROMs for the ADT expansion work.

Spike 1 (ASCII): reuses four kanji font slots with 1-byte ASCII table codes
and writes ``ABCD`` into the first ``adt_pg.bin`` record.

Spike 2 (relocation): expands the first ``adt_pg.bin`` record by +20/+40 bytes,
shifting the following stream and growing the ADD member.

The ROM is patched as raw bytes (PAZ overwrite or FAT append), never through a
filesystem rebuild, so unrelated scenes stay valid.

Usage:
    python -m tools.nds_translate.spikes --rom out/ganbaride-full/ganbaride.en.nds \
        --out-dir out/ganbaride-full
"""

from __future__ import annotations

import argparse
import shutil
import struct
from pathlib import Path

from .adt import (
    collect_all_targets,
    is_known_decoy,
    parse_strict_instructions,
    pointer_candidates,
    text_records,
)
from .font import _decode_table
from .fontpatch import PROTECTED_KANJI, _table_offsets
from .paz.add import append_member, read_member, replace_member_compact, write_member
from .paz.lzs import compress, decompress
from .rom import Rom
from .textfmt import fit_fullwidth
from .tex import parse as parse_tex, replace_pixels, set_index

ASCII_TEST_CODES = {
    "A": b"\x00A",
    "B": b"\x00B",
    "C": b"C\x00",
    "D": b"D\x00",
}


def _replace_paz_members(
    raw: bytearray,
    rom: Rom,
    paz_name: str,
    edits: dict[str, object],
    *,
    compact: bool = False,
) -> bool:
    rom_file = rom.file_by_name(paz_name)
    add_data = bytearray(decompress(raw[rom_file.start : rom_file.end]))
    for member_name, edit in edits.items():
        original = read_member(add_data, member_name)
        changed = edit(original)
        if len(changed) == len(original):
            write_member(add_data, member_name, changed)
        elif compact:
            replace_member_compact(add_data, member_name, changed)
        else:
            append_member(add_data, member_name, changed)
    compressed = compress(bytes(add_data), bits_per_unit=16, window_limit=256)
    if decompress(compressed) != bytes(add_data):
        raise RuntimeError(f"LZS roundtrip failed for {paz_name}")
    size = rom_file.end - rom_file.start
    if len(compressed) <= size:
        raw[rom_file.start : rom_file.end] = compressed + b"\x00" * (size - len(compressed))
        return False
    fat_offset = struct.unpack_from("<I", raw, 0x48)[0]
    fat_size = struct.unpack_from("<I", raw, 0x4C)[0]
    used_end = 0
    for index in range(fat_size // 8):
        start, end = struct.unpack_from("<II", raw, fat_offset + index * 8)
        if end > used_end:
            used_end = end
    new_start = (used_end + 3) & ~3
    if new_start + len(compressed) <= len(raw):
        raw[new_start : new_start + len(compressed)] = compressed
        struct.pack_into("<I", raw, fat_offset + rom_file.id * 8, new_start)
        struct.pack_into(
            "<I", raw, fat_offset + rom_file.id * 8 + 4, new_start + len(compressed)
        )
        return False
    new_start = (len(raw) + 3) & ~3
    raw.extend(b"\x00" * (new_start - len(raw)))
    raw.extend(compressed)
    struct.pack_into("<I", raw, fat_offset + rom_file.id * 8, new_start)
    struct.pack_into("<I", raw, fat_offset + rom_file.id * 8 + 4, new_start + len(compressed))
    return True


def _finish_rom(raw: bytearray, appended: bool, out_path: Path) -> None:
    if appended:
        capacity = raw[0x14]
        limit = 0x20000 << capacity
        while len(raw) > limit:
            capacity += 1
            limit = 0x20000 << capacity
            raw[0x14] = capacity
        if len(raw) < limit:
            raw.extend(b"\x00" * (limit - len(raw)))
        struct.pack_into("<I", raw, 0x80, len(raw))
        crc = 0xFFFF
        for byte in raw[:0x15E]:
            crc ^= byte
            for _ in range(8):
                crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
        struct.pack_into("<H", raw, 0x15E, crc & 0xFFFF)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(bytes(raw))


def _ascii_font_patch(table_data: bytes, atlas_data: bytes) -> tuple[bytes, bytes]:
    chars = list(_decode_table(table_data))
    offsets = _table_offsets(table_data)
    new_table = bytearray(table_data)
    texture = parse_tex(atlas_data)
    pixels = bytearray(texture.pixels)
    kanji = [i for i, ch in enumerate(chars) if 0x4E00 <= ord(ch) <= 0x9FFF]
    slots = kanji[:4]
    sources = [chars.index(ch) for ch in ("\uff21", "\uff22", "\uff23", "\uff24")]
    for slot, code, source in zip(slots, ASCII_TEST_CODES.values(), sources):
        new_table[offsets[slot] : offsets[slot] + 2] = code
        scol, srow = source % 32, source // 32
        dcol, drow = slot % 32, slot // 32
        for y in range(16):
            for x in range(16):
                set_index(
                    pixels,
                    texture,
                    dcol * 16 + x,
                    drow * 16 + y,
                    texture.index_at(scol * 16 + x, srow * 16 + y),
                )
    return bytes(new_table), replace_pixels(atlas_data, bytes(pixels))


def _ascii_record_patch(member: bytes) -> bytes:
    records = text_records(member)
    if not records:
        raise ValueError("no text records in adt_pg.bin")
    record = records[0]
    changed = bytearray(member)
    text = b"ABCD" + b"A" * (record.byte_len - 4)
    changed[record.file_offset : record.file_offset + record.byte_len] = text
    return bytes(changed)


def _relocate_record_patch(member: bytes, extra_bytes: int) -> bytes:
    records = text_records(member)
    if not records:
        raise ValueError("no text records in adt_pg.bin")
    record = records[0]
    slot_end = (record.file_offset + record.byte_len + 1 + 3) & ~3
    old_slot = slot_end - record.file_offset
    new_slot = old_slot + extra_bytes
    text_budget = new_slot - 2
    visible_budget = min(text_budget, 30)
    sample = (
        "This is a much longer test line"
        if extra_bytes <= 20
        else "Longer line ok"
    )
    text = fit_fullwidth(sample, visible_budget)
    max_chars = text_budget // 2
    text = text + "\u3000" * (max_chars - len(text))
    encoded = text.encode("shift_jis")
    if len(encoded) != text_budget:
        raise RuntimeError("expanded text did not fill its budget")
    new_block = encoded + b"\x00" * (new_slot - len(encoded))
    if len(new_block) != new_slot:
        raise RuntimeError("unexpected expanded block size")
    shifted_tail = [
        candidate
        for candidate in pointer_candidates(member)
        if candidate.value >= record.file_offset
        and not is_known_decoy(candidate.opcode, candidate.operand_offset)
    ]
    if shifted_tail:
        raise RuntimeError(
            "adt_pg.bin has non-decoy pointers into the shifted tail; "
            f"relocation needed at {shifted_tail[:4]}"
        )
    return member[: record.file_offset] + new_block + member[slot_end:]


def _encode_text_insn(payload: bytes) -> bytes:
    if b"\x00" in payload:
        raise ValueError("inline text payload cannot contain NUL")
    raw = b"\x00\x60\xfe\xfe" + payload + b"\x00"
    return raw + b"\x00" * ((-len(raw)) & 3)


def _pack_op(opcode: int, *args: int) -> bytes:
    return struct.pack("<HH" + "I" * len(args), opcode, 0xFEFE, *args)


def _emit_jump_0003(source_offset: int, target_offset: int) -> bytes:
    delta = target_offset - (source_offset + 4)
    return struct.pack("<HHi", 0x0003, 0xFEFE, delta)


def _trampoline_replace(
    data: bytes, start: int, end: int, new_code: bytes
) -> bytes:
    if end - start < 8:
        raise ValueError("trampoline block must be at least 8 bytes")
    targets = collect_all_targets(data)
    interior = [target for target in targets if start < target < end]
    if interior:
        raise ValueError(
            f"incoming targets inside trampoline block {start:#x}..{end:#x}: "
            f"{interior[:4]}"
        )
    out = bytearray(data)
    if len(out) % 4:
        out.extend(b"\x00" * ((-len(out)) & 3))
    pool_offset = len(out)
    out[start : start + 8] = _emit_jump_0003(start, pool_offset)
    out[start + 8 : end] = b"\x00" * (end - start - 8)
    out.extend(new_code)
    return_offset = len(out)
    out.extend(_emit_jump_0003(return_offset, end))
    return bytes(out)


def _find_first_dialogue_block(data: bytes) -> tuple[int, int, int]:
    instructions = parse_strict_instructions(data)
    for index, ins in enumerate(instructions):
        if ins.opcode != 0x6001 or ins.size < 12:
            continue
        if _u32_from(data, ins.offset + 4) != 2:
            continue
        speaker_arg = _u32_from(data, ins.offset + 8)
        for later in instructions[index + 1 :]:
            if later.opcode == 0x6001 and _u32_from(data, later.offset + 4) == 4:
                return ins.offset, later.offset + later.size, speaker_arg
    raise ValueError("no 0x6001(2, x) .. 0x6001(4, 0) dialogue block")


def _u32_from(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def _spike_a_font_patch(table_data: bytes, atlas_data: bytes) -> tuple[bytes, bytes]:
    chars = list(_decode_table(table_data))
    offsets = _table_offsets(table_data)
    new_table = bytearray(table_data)
    texture = parse_tex(atlas_data)
    pixels = bytearray(texture.pixels)
    slots = [
        index
        for index, char in enumerate(chars)
        if 0x4E00 <= ord(char) <= 0x9FFF and char not in PROTECTED_KANJI
    ][:2]
    sources = [chars.index("\uff23"), chars.index("\uff24")]
    codes = (b"C\x00", b"D\x00")
    for slot, code, source in zip(slots, codes, sources):
        new_table[offsets[slot] : offsets[slot] + 2] = code
        scol, srow = source % 32, source // 32
        dcol, drow = slot % 32, slot // 32
        for y in range(16):
            for x in range(16):
                set_index(
                    pixels,
                    texture,
                    dcol * 16 + x,
                    drow * 16 + y,
                    texture.index_at(scol * 16 + x, srow * 16 + y),
                )
    return bytes(new_table), replace_pixels(atlas_data, bytes(pixels))


def _spike_a_dialogue(data: bytes) -> bytes:
    block_start, block_end, speaker_arg = _find_first_dialogue_block(data)
    code = bytearray()
    code.extend(_pack_op(0x6001, 2, speaker_arg))
    code.extend(_encode_text_insn(b"C" * 30))
    code.extend(_pack_op(0x6001, 1, 0))
    code.extend(_encode_text_insn(b"D" * 15))
    code.extend(_pack_op(0x6001, 0, 0))
    code.extend(_encode_text_insn(b"D" * 15))
    code.extend(_pack_op(0x6001, 1, 0))
    code.extend(_encode_text_insn(b"C" * 15))
    code.extend(_pack_op(0x6001, 4, 0))
    return _trampoline_replace(data, block_start, block_end, bytes(code))


def _copy_sav(source: Path, out: Path) -> None:
    sav = source.with_suffix(".sav")
    if sav.is_file():
        shutil.copyfile(sav, out.with_suffix(".sav"))


def build_ascii_spike(source: Path, out_dir: Path) -> Path:
    rom = Rom(source)
    raw = bytearray(rom.raw)
    appended = False
    for paz_name in ("adv_cmn0.paz", "adv_cmn1.paz"):
        try:
            rom.file_by_name(paz_name)
        except KeyError:
            continue
        rf = rom.file_by_name(paz_name)
        add_data = bytearray(decompress(raw[rf.start : rf.end]))
        table = read_member(add_data, "adv_font.bin")
        atlas = read_member(add_data, "adv_font.tex")
        new_table, new_atlas = _ascii_font_patch(table, atlas)
        appended |= _replace_paz_members(
            raw,
            rom,
            paz_name,
            {
                "adv_font.bin": lambda _data, t=new_table: t,
                "adv_font.tex": lambda _data, a=new_atlas: a,
            },
        )
    appended |= _replace_paz_members(
        raw, rom, "adt_pg.paz", {"adt_pg.bin": _ascii_record_patch}
    )
    out = out_dir / "spike-ascii.nds"
    _finish_rom(raw, appended, out)
    _copy_sav(source, out)
    return out


def build_relocate_spike(source: Path, out_dir: Path, extra_bytes: int) -> Path:
    rom = Rom(source)
    raw = bytearray(rom.raw)
    appended = _replace_paz_members(
        raw,
        rom,
        "adt_pg.paz",
        {"adt_pg.bin": lambda data, delta=extra_bytes: _relocate_record_patch(data, delta)},
    )
    out = out_dir / f"spike-relocate-{extra_bytes}.nds"
    _finish_rom(raw, appended, out)
    _copy_sav(source, out)
    return out


def build_spike_a(source: Path, out_dir: Path) -> Path:
    rom = Rom(source)
    raw = bytearray(rom.raw)
    appended = False
    for paz_name in ("adv_cmn0.paz", "adv_cmn1.paz"):
        try:
            rf = rom.file_by_name(paz_name)
        except KeyError:
            continue
        add_data = bytearray(decompress(raw[rf.start : rf.end]))
        table = read_member(add_data, "adv_font.bin")
        atlas = read_member(add_data, "adv_font.tex")
        new_table, new_atlas = _spike_a_font_patch(table, atlas)
        appended |= _replace_paz_members(
            raw,
            rom,
            paz_name,
            {
                "adv_font.bin": lambda _data, t=new_table: t,
                "adv_font.tex": lambda _data, a=new_atlas: a,
            },
        )
    appended |= _replace_paz_members(
        raw, rom, "adt_pg.paz", {"adt_pg.bin": _spike_a_dialogue}
    )
    out = out_dir / "spike-a.nds"
    _finish_rom(raw, appended, out)
    _copy_sav(source, out)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    source = Path(args.rom)
    out_dir = Path(args.out_dir)
    outputs = [
        build_ascii_spike(source, out_dir),
        build_relocate_spike(source, out_dir, 20),
        build_relocate_spike(source, out_dir, 40),
        build_spike_a(source, out_dir),
    ]
    for output in outputs:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
