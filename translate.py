#!/usr/bin/env python3
"""Kamen Rider Battle: Ganbaride (NDS) - English translation patcher.

Usage:
    python translate.py
    python translate.py "<rom>.nds"
    python translate.py <rom.nds> --out translated.nds [--strict]

When no ROM path is given, the script searches the script/current directory
(recursively) for a .nds matching the supported SHA-1. The original ROM is
never modified. Output is written next to the input as ``<name>.en.nds``
unless ``--out`` is given.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path

__version__ = "0.1.0-untested"
SUPPORTED_SHA1 = "029acbe552a0354d7f7ee5778524f444813d6766"
MARKER = b"\x60\xfe\xfe"
FULLWIDTH_SPACE = "\u3000"

_PUNCTUATION = {
    ".": "\uff0e", ",": "\uff0c", "!": "\uff01", "?": "\uff1f", "-": "\u2212",
    "/": "\uff0f", "&": "\uff06", "+": "\uff0b", "(": "\uff08", ")": "\uff09",
    ":": "\uff1a", ";": "\uff1b", "'": "\u2019", '"': "\u201d", "%": "\uff05",
    "*": "", "#": "\uff03", "@": "\uff20", "[": "\uff08", "]": "\uff09",
    "{": "", "}": "", "<": "", ">": "", "=": "\uff1d", "_": "", "\\": "",
    "|": "", "~": "\u301c", "^": "", "`": "\u2019",
}


def to_fullwidth(text: str) -> str:
    output = []
    for char in text:
        if char == " ":
            output.append(FULLWIDTH_SPACE)
        elif "A" <= char <= "Z":
            output.append(chr(0xFF21 + ord(char) - ord("A")))
        elif "a" <= char <= "z":
            output.append(chr(0xFF41 + ord(char) - ord("a")))
        elif "0" <= char <= "9":
            output.append(chr(0xFF10 + ord(char) - ord("0")))
        elif char in _PUNCTUATION:
            output.append(_PUNCTUATION[char])
        elif (
            0xFF01 <= ord(char) <= 0xFF5E
            or 0x3000 <= ord(char) <= 0x30FF
            or 0x4E00 <= ord(char) <= 0x9FFF
            or char in "\u2019\u201c\u201d"
        ):
            output.append(char)
    return "".join(output)


def encode_fullwidth(text: str, byte_len: int) -> bytes | None:
    converted = to_fullwidth(text)
    max_chars = byte_len // 2
    if len(converted) > max_chars:
        converted = converted[:max_chars]
        space = converted.rfind(FULLWIDTH_SPACE)
        if space > 0:
            converted = converted[:space]
        converted = converted.rstrip(FULLWIDTH_SPACE)
    try:
        encoded = converted.encode("shift_jis")
    except UnicodeEncodeError:
        return None
    if len(encoded) % 2:
        encoded += b" "
    if len(encoded) > byte_len:
        return None
    pad = byte_len - len(encoded)
    return encoded + FULLWIDTH_SPACE.encode("shift_jis") * (pad // 2) + (b" " if pad % 2 else b"")


def encode_ascii(text: str, byte_len: int) -> bytes | None:
    try:
        encoded = text.encode("ascii")
    except UnicodeEncodeError:
        return None
    if len(encoded) > byte_len:
        return None
    return encoded + b" " * (byte_len - len(encoded))


def u32(data: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def decompress(src: bytes) -> bytes:
    if src[:4] != b"LZS\x00":
        raise ValueError("not an LZS stream")
    num_size_bits = src[0x05]
    bits_per_unit = src[0x06]
    min_word_size = src[0x19]
    comd = u32(src, 0x08)
    rawd = u32(src, 0x0C)
    out_size = u32(src, 0x10)
    tail_n = src[0x18]
    tail = src[0x1C : 0x1C + tail_n]
    size_mask = 0xFFFF >> (16 - num_size_bits)
    unit = {8: 1, 16: 2, 32: 4}[bits_per_unit]
    out = bytearray()
    units = out_size // unit
    c, r = comd, rawd

    while units > 0:
        bits = 16
        flags = struct.unpack_from("<H", src, c)[0]
        c += 2
        while units > 0 and bits > 0:
            if flags & 1:
                out += src[r : r + unit]
                r += unit
                units -= 1
            else:
                word = struct.unpack_from("<H", src, c)[0]
                c += 2
                size = (word & size_mask) + min_word_size
                offset = word >> num_size_bits
                units -= size
                if unit == 1:
                    start = len(out) - offset
                    for index in range(size):
                        out.append(out[start + index])
                else:
                    start = len(out) - offset * unit
                    for index in range(size):
                        out += out[start + index * unit : start + (index + 1) * unit]
            bits -= 1
            flags >>= 1

    out += tail
    return bytes(out)


def compress(data: bytes, *, bits_per_unit: int = 16, min_match: int = 3, window_limit: int = 256) -> bytes:
    unit = {8: 1, 16: 2, 32: 4}[bits_per_unit]
    if len(data) % unit:
        raise ValueError("data length must be a multiple of the unit size")

    num_size_bits = 3
    min_word_size = min_match
    size_mask = 0xFFFF >> (16 - num_size_bits)
    max_len = size_mask + min_word_size
    max_offset = 0xFFFF >> num_size_bits
    units = len(data) // unit
    values = [data[i : i + unit] for i in range(0, len(data), unit)]

    tokens: list[tuple[bool, int, int, bytes]] = []
    table: dict[bytes, list[int]] = {}
    pos = 0

    def remember(index: int) -> None:
        if index + 3 > units:
            return
        key = b"".join(values[index : index + 3])
        bucket = table.setdefault(key, [])
        bucket.append(index)
        if len(bucket) > window_limit:
            del bucket[0]

    def find_match(index: int) -> tuple[int, int]:
        if index + min_match > units:
            return 0, 0
        key = b"".join(values[index : index + 3])
        best_len = 0
        best_off = 0
        for candidate in reversed(table.get(key, [])):
            offset = index - candidate
            if offset <= 0 or offset > max_offset:
                continue
            length = 0
            limit = min(max_len, units - index)
            while length < limit and values[candidate + length] == values[index + length]:
                length += 1
            if length > best_len:
                best_len = length
                best_off = offset
                if length >= 256:
                    break
        return best_len, best_off

    while pos < units:
        best_len, best_off = find_match(pos)
        if best_len >= min_match:
            tokens.append((False, best_len, best_off, b""))
            for index in range(pos, min(pos + best_len, units)):
                remember(index)
            pos += best_len
        else:
            tokens.append((True, 1, 0, values[pos]))
            remember(pos)
            pos += 1

    comd = bytearray()
    rawd = bytearray()
    for start in range(0, len(tokens), 16):
        group = tokens[start : start + 16]
        flags = 0
        for bit, (is_raw, _length, _offset, _raw) in enumerate(group):
            if is_raw:
                flags |= 1 << bit
        comd += struct.pack("<H", flags)
        for is_raw, length, offset, raw in group:
            if is_raw:
                rawd += raw
            else:
                word = ((offset << num_size_bits) | (length - min_word_size)) & 0xFFFF
                comd += struct.pack("<H", word)

    header = bytearray(0x1C)
    header[0:4] = b"LZS\x00"
    header[4] = 0x05
    header[5] = num_size_bits
    header[6] = bits_per_unit
    struct.pack_into("<I", header, 0x08, 0x1C)
    struct.pack_into("<I", header, 0x0C, 0x1C + len(comd))
    struct.pack_into("<I", header, 0x10, len(data))
    header[0x18] = 0
    header[0x19] = min_word_size
    return bytes(header) + bytes(comd) + bytes(rawd)


def parse_add(data: bytes | bytearray) -> list[tuple[str, int, int]]:
    if data[:4] != b"add\x00":
        raise ValueError("not an ADD archive")
    version = data[4]
    offset = u32(data, 8)
    files = u32(data, 16) if version <= 4 else u32(data, 12)
    position = offset
    members: list[tuple[str, int, int]] = []
    for _ in range(files):
        if position + 32 > len(data):
            break
        data_offset = u32(data, position)
        size = u32(data, position + 4)
        name_offset = u32(data, position + 16)
        position += 32
        name = ""
        if name_offset and name_offset < len(data):
            end = data.find(b"\x00", name_offset)
            end = len(data) if end < 0 else end
            name = bytes(data[name_offset:end]).decode("latin1")
        members.append((name, data_offset, size))
    return members


class StoryError(ValueError):
    pass


STORY_FIELDS = (
    "id",
    "member",
    "paz",
    "offset",
    "speaker",
    "english",
    "block_end",
    "pure",
    "prefix",
    "preserve_interior",
)
MAX_CELLS_PER_LINE = 15
MAX_LINES_PER_SCREEN = 2


def canonical_ws(text: str) -> str:
    joined = " ".join(text.split())
    return re.sub(r"(?<=\S)- (?=\S)", "", joined)


def paginate_english(text: str) -> list[list[str]]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for word in words:
        if len(word) > MAX_CELLS_PER_LINE:
            if cur:
                lines.append(cur)
                cur = ""
            step = MAX_CELLS_PER_LINE - 1
            while len(word) > MAX_CELLS_PER_LINE:
                lines.append(word[:step] + "-")
                word = word[step:]
            cur = word
            continue
        candidate = f"{cur} {word}".strip()
        if len(candidate) <= MAX_CELLS_PER_LINE:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if not lines:
        lines = [" "]
    return [
        lines[index : index + MAX_LINES_PER_SCREEN]
        for index in range(0, len(lines), MAX_LINES_PER_SCREEN)
    ]


def encode_ascii_payload(line: str) -> bytes:
    for char in line:
        if not (0x20 <= ord(char) <= 0x7E):
            raise StoryError(f"non-ASCII character {char!r} in dialogue line")
    payload = line.encode("ascii")
    if len(payload) > MAX_CELLS_PER_LINE:
        raise StoryError(f"line exceeds {MAX_CELLS_PER_LINE} cells: {line!r}")
    while len(payload) % 4 != 3:
        payload += b" "
    if len(payload) > MAX_CELLS_PER_LINE:
        raise StoryError(f"encoded line exceeds {MAX_CELLS_PER_LINE} bytes")
    return payload


def pack_command(arg0: int, arg1: int) -> bytes:
    return struct.pack("<HHII", 0x6001, 0xFEFE, arg0, arg1)


def encode_text_insn(payload: bytes) -> bytes:
    if b"\x00" in payload:
        raise StoryError("inline text payload cannot contain NUL")
    raw = b"\x00\x60\xfe\xfe" + payload + b"\x00"
    return raw + b"\x00" * ((-len(raw)) & 3)


def compile_dialogue_block(speaker_arg: int, english: str) -> bytes:
    if not english.strip():
        english = " "
    screens = paginate_english(english)
    lines: list[str] = []
    for screen in screens:
        if len(screen) > MAX_LINES_PER_SCREEN:
            raise StoryError("dialogue screen exceeds two lines")
        for line in screen:
            if len(line) > MAX_CELLS_PER_LINE:
                raise StoryError(f"line exceeds {MAX_CELLS_PER_LINE} cells: {line!r}")
            encode_ascii_payload(line)
            lines.append(line)
    reconstructed = " ".join(lines)
    if canonical_ws(reconstructed) != canonical_ws(english):
        raise StoryError(
            f"compiled dialogue mismatch: {reconstructed!r} != {english!r}"
        )
    out = bytearray()
    out.extend(pack_command(2, speaker_arg))
    for screen_index, screen in enumerate(screens):
        if screen_index > 0:
            out.extend(pack_command(1, 0))
        for line_index, line in enumerate(screen):
            if line_index > 0:
                out.extend(pack_command(0, 0))
            out.extend(encode_text_insn(encode_ascii_payload(line)))
    out.extend(pack_command(4, 0))
    return bytes(out)


def emit_jump_0003(source_offset: int, target_offset: int) -> bytes:
    delta = target_offset - (source_offset + 4)
    return struct.pack("<HHi", 0x0003, 0xFEFE, delta)


def load_story_override(path: Path) -> dict[str, list[dict[str, object]]]:
    groups: dict[str, list[dict[str, object]]] = {}
    seen: set[tuple[str, int]] = set()
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            raise StoryError(f"{path}:{line_number}: blank line")
        try:
            data = json.loads(line)
        except json.JSONDecodeError as error:
            raise StoryError(f"{path}:{line_number}: invalid JSON") from error
        if not isinstance(data, dict):
            raise StoryError(f"{path}:{line_number}: entry must be an object")
        for field in STORY_FIELDS:
            if field not in data:
                raise StoryError(f"{path}:{line_number}: missing field {field!r}")
        member = str(data["member"])
        try:
            offset = int(data["offset"])
            speaker = int(data["speaker"])
            block_end = int(data["block_end"])
        except (TypeError, ValueError) as error:
            raise StoryError(
                f"{path}:{line_number}: invalid integer field"
            ) from error
        key = (member, offset)
        if key in seen:
            raise StoryError(f"{path}:{line_number}: duplicate {member}@{offset:#x}")
        seen.add(key)
        data["speaker"] = speaker
        data["block_end"] = block_end
        data["english"] = str(data["english"])
        data["paz"] = str(data["paz"])
        data["prefix"] = str(data["prefix"])
        if not isinstance(data["pure"], bool):
            raise StoryError(f"{path}:{line_number}: 'pure' must be boolean")
        if not isinstance(data["preserve_interior"], bool):
            raise StoryError(
                f"{path}:{line_number}: 'preserve_interior' must be boolean"
            )
        groups.setdefault(member, []).append(data)
    if not groups:
        raise StoryError(f"{path}: empty story override")
    return groups


def story_member_order(groups: dict[str, list[dict[str, object]]]) -> list[str]:
    known = ["adt_pg.bin"] + [f"adt_{index:02d}.bin" for index in range(24)]
    order = [member for member in known if member in groups]
    order.extend(sorted(set(groups) - set(order)))
    return order


def compile_story_block(row: dict[str, object]) -> bytes:
    speaker_arg = int(row["speaker"])
    english = str(row["english"])
    pure = bool(row["pure"])
    if pure:
        return compile_dialogue_block(speaker_arg, english)
    prefix_hex = str(row["prefix"])
    if not prefix_hex:
        raise StoryError("mixed dialogue block has no preserved prefix")
    try:
        prefix = bytes.fromhex(prefix_hex)
    except ValueError as error:
        raise StoryError("mixed dialogue block prefix is invalid hex") from error
    if not prefix:
        raise StoryError("mixed dialogue block prefix is empty")
    base = compile_dialogue_block(speaker_arg, english)
    return base[:12] + prefix + base[12:]


def apply_story_blocks(
    member_name: str,
    member: bytes,
    rows: list[dict[str, object]],
) -> bytes:
    out = bytearray(member)
    if len(out) % 4:
        out.extend(b"\x00" * ((-len(out)) & 3))
    entries: list[tuple[int, int, bytes]] = []
    previous_end = 0
    for row in sorted(rows, key=lambda item: int(item["offset"])):
        start = int(row["offset"])
        end = int(row["block_end"])
        if not 0 <= start < end <= len(member):
            raise StoryError(
                f"{member_name}: block {start:#x}..{end:#x} outside member"
            )
        if end - start < 8:
            raise StoryError(f"{member_name}: block at {start:#x} is under 8 bytes")
        if start < previous_end:
            raise StoryError(f"{member_name}: overlapping block at {start:#x}")
        previous_end = end
        code = compile_story_block(row)
        if len(code) % 4:
            raise StoryError(f"{member_name}: compiled block is not 4-byte aligned")
        entries.append((start, end, code))
    free_ranges: list[list[int]] = [
        [int(row["offset"]) + 8, int(row["block_end"])]
        for row in rows
        if not bool(row["preserve_interior"])
    ]
    chunks = sorted(
        ((len(code) + 8, start, end, code) for start, end, code in entries),
        key=lambda item: (-item[0], item[1]),
    )
    assigned: dict[int, tuple[int, bytes]] = {}
    overflow: list[tuple[int, int, bytes]] = []
    for size, start, end, code in chunks:
        best: tuple[int, int, int] | None = None
        for index, (range_start, range_end) in enumerate(free_ranges):
            capacity = range_end - range_start
            if capacity < size:
                continue
            if best is None or capacity < best[0] or (
                capacity == best[0] and index < best[1]
            ):
                best = (capacity, index, range_start)
        if best is None:
            overflow.append((start, end, code))
            continue
        _capacity, index, address = best
        free_ranges[index][0] = address + size
        if free_ranges[index][0] >= free_ranges[index][1]:
            free_ranges.pop(index)
        assigned[start] = (address, code)
    for start, _end, code in sorted(overflow, key=lambda item: item[0]):
        if len(out) % 4:
            out.extend(b"\x00" * ((-len(out)) & 3))
        address = len(out)
        assigned[start] = (address, code)
        out.extend(b"\x00" * (len(code) + 8))
    for start, end, _code in entries:
        address, stored = assigned[start]
        out[start : start + 8] = emit_jump_0003(start, address)
        out[address : address + len(stored)] = stored
        out[address + len(stored) : address + len(stored) + 8] = emit_jump_0003(
            address + len(stored), end
        )
    return bytes(out)


def _add_member_entry(add: bytearray, name: str) -> tuple[int, int, int]:
    version = add[4]
    position = u32(add, 8)
    files = u32(add, 16) if version <= 4 else u32(add, 12)
    for _ in range(files):
        if position + 32 > len(add):
            break
        name_offset = u32(add, position + 16)
        entry_name = ""
        if name_offset and name_offset < len(add):
            end = add.find(b"\x00", name_offset)
            if end < 0:
                end = len(add)
            entry_name = bytes(add[name_offset:end]).decode("latin1")
        if entry_name == name:
            return position, u32(add, position), u32(add, position + 4)
        position += 32
    raise StoryError(f"ADD member {name} not found")


def replace_add_member(add: bytearray, name: str, payload: bytes) -> None:
    _add_member_entry(add, name)
    members = parse_add(add)
    table_offset = u32(add, 8)
    prefix_len = min(offset for _name, offset, _size in members)
    rebuilt = bytearray(add[:prefix_len])
    offsets: list[tuple[int, int]] = []
    for member_name, offset, size in members:
        chunk = payload if member_name == name else bytes(add[offset : offset + size])
        padding = (-len(rebuilt)) & 15
        if padding:
            rebuilt.extend(b"\x00" * padding)
        offsets.append((len(rebuilt), len(chunk)))
        rebuilt.extend(chunk)
    for index, (offset, size) in enumerate(offsets):
        position = table_offset + index * 32
        struct.pack_into("<II", rebuilt, position, offset, size)
    if len(add) >= 24 and u32(add, 20) == len(add):
        struct.pack_into("<I", rebuilt, 20, len(rebuilt))
    add[:] = rebuilt


def place_paz(
    raw: bytearray,
    file_id: int,
    start: int,
    end: int,
    compressed: bytes,
) -> bool:
    size = end - start
    if len(compressed) <= size:
        raw[start:end] = compressed + b"\x00" * (size - len(compressed))
        return False
    fat_offset = u32(raw, 0x48)
    fat_size = u32(raw, 0x4C)
    used_end = 0
    for index in range(fat_size // 8):
        _entry_start, entry_end = struct.unpack_from(
            "<II", raw, fat_offset + index * 8
        )
        if entry_end > used_end:
            used_end = entry_end
    new_start = (used_end + 3) & ~3
    if new_start + len(compressed) <= len(raw):
        raw[new_start : new_start + len(compressed)] = compressed
        struct.pack_into(
            "<II", raw, fat_offset + file_id * 8, new_start, new_start + len(compressed)
        )
        return False
    new_start = (len(raw) + 3) & ~3
    raw.extend(b"\x00" * (new_start - len(raw)))
    raw.extend(compressed)
    struct.pack_into(
        "<II", raw, fat_offset + file_id * 8, new_start, new_start + len(compressed)
    )
    return True


def finalize_rom_header(raw: bytearray) -> None:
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


def apply_story_phase(
    raw: bytearray,
    groups: dict[str, list[dict[str, object]]],
    paz_file_ids: dict[str, int],
    member_blocks: dict[str, int] | None,
) -> tuple[int, int, int, bool]:
    fat_offset = u32(raw, 0x48)
    fat_size = u32(raw, 0x4C)
    max_files = fat_size // 8
    if member_blocks is not None:
        missing = sorted(set(member_blocks) - set(groups))
        extra = sorted(set(groups) - set(member_blocks))
        if missing or extra:
            raise StoryError(
                f"member set mismatch: missing={missing[:3]} extra={extra[:3]}"
            )
    plans: list[tuple[int, int, int, str, bytes]] = []
    blocks = 0
    errors = 0
    for member_name in story_member_order(groups):
        rows = groups[member_name]
        try:
            if member_blocks is not None:
                if len(rows) != member_blocks.get(member_name):
                    raise StoryError(
                        f"expected {member_blocks.get(member_name)} blocks, "
                        f"got {len(rows)}"
                    )
            paz_names = {str(row["paz"]) for row in rows}
            if len(paz_names) != 1:
                raise StoryError(f"inconsistent PAZ names {sorted(paz_names)}")
            paz_name = next(iter(paz_names))
            file_id = paz_file_ids.get(paz_name)
            if file_id is None:
                raise StoryError(f"unknown PAZ {paz_name}")
            if not 0 <= file_id < max_files:
                raise StoryError(f"file_id {file_id} outside FAT")
            start, end = struct.unpack_from("<II", raw, fat_offset + file_id * 8)
            if start == 0 and end == 0:
                raise StoryError(f"{paz_name} has no FAT entry")
            if start >= end or end > len(raw):
                raise StoryError(
                    f"{paz_name} has invalid FAT range {start:#x}..{end:#x}"
                )
            add_data = bytearray(decompress(bytes(raw[start:end])))
            members = {name: (offset, size) for name, offset, size in parse_add(add_data)}
            if member_name not in members:
                raise StoryError(f"{paz_name} has no member {member_name}")
            member_offset, member_size = members[member_name]
            base_member = bytes(add_data[member_offset : member_offset + member_size])
            new_member = apply_story_blocks(member_name, base_member, rows)
            replace_add_member(add_data, member_name, new_member)
            compressed = compress(bytes(add_data), bits_per_unit=16, window_limit=256)
            if decompress(compressed) != bytes(add_data):
                raise StoryError(f"LZS roundtrip failed for {paz_name}")
            plans.append((file_id, start, end, paz_name, compressed))
            blocks += len(rows)
        except (StoryError, KeyError, TypeError, struct.error, ValueError) as error:
            errors += 1
            print(f"warning: story {member_name}: {error}", file=sys.stderr)
    appended = False
    for file_id, start, end, _paz_name, compressed in plans:
        appended |= place_paz(raw, file_id, start, end, compressed)
    return blocks, len(plans), errors, appended


def load_data_dir() -> Path:
    base = Path(__file__).resolve().parent
    for candidate in (base / "data" / "ganbaride", base / "data"):
        if (candidate / "patches.json").is_file():
            return candidate
    raise SystemExit("data bundle not found: expected data/ganbaride/patches.json next to translate.py")


def rom_search_roots() -> list[Path]:
    roots: list[Path] = []
    for root in (Path(__file__).resolve().parent, Path.cwd().resolve()):
        if root not in roots:
            roots.append(root)
    return roots


def find_supported_rom() -> Path | None:
    candidates: list[Path] = []
    seen: set[Path] = set()
    for root in rom_search_roots():
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.nds")):
            try:
                resolved = path.resolve()
            except OSError:
                continue
            if resolved in seen or not resolved.is_file():
                continue
            seen.add(resolved)
            candidates.append(resolved)
    if not candidates:
        roots = ", ".join(str(root) for root in rom_search_roots())
        print(
            f"error: no .nds ROM found in {roots}\n"
            "Put the supported ROM next to translate.py or pass its path as an argument.",
            file=sys.stderr,
        )
        return None
    matches: list[Path] = []
    other: list[str] = []
    for path in candidates:
        try:
            digest = hashlib.sha1(path.read_bytes()).hexdigest()
        except OSError as error:
            print(f"warning: cannot read {path}: {error}", file=sys.stderr)
            continue
        if digest == SUPPORTED_SHA1:
            matches.append(path)
        else:
            other.append(f"{path} (sha1 {digest})")
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        print(
            "error: multiple supported ROMs found; pass one explicitly:",
            file=sys.stderr,
        )
        for path in matches:
            print(f"  {path}", file=sys.stderr)
        return None
    print(
        "error: found .nds files but none matches the supported SHA-1 "
        f"{SUPPORTED_SHA1}",
        file=sys.stderr,
    )
    for line in other[:5]:
        print(f"  {line}", file=sys.stderr)
    if len(other) > 5:
        print(f"  ... and {len(other) - 5} more", file=sys.stderr)
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=f"Patch Ganbaride (NDS) to English ({__version__})."
    )
    parser.add_argument("rom", nargs="?", help="input ROM (.nds); auto-detected if omitted")
    parser.add_argument("--out", help="output ROM path")
    parser.add_argument(
        "--strict", action="store_true", help="fail if any string is missing or overflows"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    print(f"Ganbaride English Patcher {__version__} (untested prerelease)")
    if args.rom:
        rom_path = Path(args.rom)
        if not rom_path.is_file():
            print(f"error: ROM not found: {rom_path}", file=sys.stderr)
            return 2
    else:
        found = find_supported_rom()
        if found is None:
            return 2
        rom_path = found
        print(f"Found ROM: {rom_path}")
    raw = bytearray(rom_path.read_bytes())
    digest = hashlib.sha1(raw).hexdigest()
    if digest != SUPPORTED_SHA1:
        print(
            f"error: unsupported ROM\n  expected SHA-1 {SUPPORTED_SHA1}\n  got      {digest}",
            file=sys.stderr,
        )
        return 3

    data_dir = load_data_dir()
    patches = json.loads((data_dir / "patches.json").read_text(encoding="utf-8"))
    texture_patches: dict[int, list[dict[str, object]]] = {}
    texture_path = data_dir / "texture-patches.json"
    if texture_path.is_file():
        for entry in json.loads(texture_path.read_text(encoding="utf-8")).get("patches", []):
            texture_patches.setdefault(int(entry["file_id"]), []).append(entry)
    translations = {}
    with (data_dir / "translations.jsonl").open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                item = json.loads(line)
                if "i" in item:
                    translations[item["i"]] = item["t"]
                else:
                    translations[item["k"]] = item["t"]

    fat_offset = u32(raw, 0x48)
    fat_size = u32(raw, 0x4C)
    max_files = fat_size // 8
    missing = 0
    overflows = 0
    non_ascii = 0
    archive_errors = 0
    patched = 0
    files_patched = 0
    appended = 0
    details: list[str] = []
    texture_applied = 0
    texture_total = sum(len(entries) for entries in texture_patches.values())
    texture_missing = 0

    text_files = {int(entry["file_id"]): entry for entry in patches["files"]}
    file_ids = sorted(set(text_files) | set(texture_patches))

    for file_id in file_ids:
        file_entry = text_files.get(file_id)
        if file_entry is not None:
            paz_name = file_entry["paz"]
        else:
            first_texture = texture_patches.get(file_id, [])
            paz_name = first_texture[0].get("paz", str(file_id)) if first_texture else str(file_id)
        if not 0 <= file_id < max_files:
            print(
                f"warning: {paz_name} file_id {file_id} outside FAT ({max_files} entries)",
                file=sys.stderr,
            )
            archive_errors += 1
            if file_id in texture_patches:
                texture_missing += len(texture_patches[file_id])
            continue
        start = u32(raw, fat_offset + file_id * 8)
        end = u32(raw, fat_offset + file_id * 8 + 4)
        if start == 0 and end == 0:
            if file_id in texture_patches:
                skipped = len(texture_patches[file_id])
                texture_missing += skipped
                print(
                    f"warning: texture-only archive {paz_name} (file_id {file_id}) has no FAT entry",
                    file=sys.stderr,
                )
            if file_entry is not None:
                archive_errors += 1
                print(
                    f"warning: {paz_name} (file_id {file_id}) has no FAT entry",
                    file=sys.stderr,
                )
            continue
        if start >= end or end > len(raw):
            print(
                f"warning: {paz_name} (file_id {file_id}) has invalid FAT range {start:#x}..{end:#x}",
                file=sys.stderr,
            )
            archive_errors += 1
            if file_id in texture_patches:
                texture_missing += len(texture_patches[file_id])
            continue
        original = bytes(raw[start:end])
        try:
            add = bytearray(decompress(original))
            members = {name: (offset, size) for name, offset, size in parse_add(add)}
        except Exception as error:
            print(f"warning: cannot decode {paz_name}: {error}", file=sys.stderr)
            archive_errors += 1
            if file_id in texture_patches:
                texture_missing += len(texture_patches[file_id])
            continue

        changed = False
        if file_entry is not None:
            for member_name, patch_list in file_entry["members"].items():
                if member_name not in members:
                    archive_errors += 1
                    print(f"warning: {paz_name} has no member {member_name}", file=sys.stderr)
                    continue
                member_offset, member_size = members[member_name]
                member_data = bytearray(add[member_offset : member_offset + member_size])
                for patch in patch_list:
                    text = translations.get(patch.get("i", "")) or translations.get(patch["k"])
                    if not text:
                        missing += 1
                        continue
                    length = int(patch["l"])
                    if patch.get("x") == "marker":
                        payload = encode_fullwidth(text, length)
                    else:
                        payload = encode_ascii(text, length)
                    if payload is None:
                        overflows += 1
                        if len(details) < 10:
                            details.append(f"overflow {patch['k']}: {text!r} does not fit {length} bytes")
                        continue
                    offset = int(patch["o"])
                    if patch.get("x") == "marker":
                        prefix = int(patch.get("p", offset - 3))
                        if bytes(member_data[prefix : prefix + 3]) != MARKER:
                            print(f"error: marker mismatch in {member_name} at {offset:#x}", file=sys.stderr)
                            return 4
                    member_data[offset : offset + length] = payload
                    patched += 1
                    changed = True
                add[member_offset : member_offset + member_size] = member_data

        for entry in texture_patches.get(file_id, []):
            member_name = entry["member"]
            if member_name not in members:
                texture_missing += 1
                print(
                    f"warning: {paz_name} has no texture member {member_name}",
                    file=sys.stderr,
                )
                continue
            member_offset, member_size = members[member_name]
            member_data = bytearray(add[member_offset : member_offset + member_size])
            applied = True
            for offset_in_member, value in entry["bytes"]:
                offset_in_member = int(offset_in_member)
                if not 0 <= offset_in_member < len(member_data):
                    applied = False
                    break
                member_data[offset_in_member] = int(value)
            if not applied:
                texture_missing += 1
                print(
                    f"warning: texture patch outside member {paz_name}/{member_name}",
                    file=sys.stderr,
                )
                continue
            add[member_offset : member_offset + member_size] = member_data
            texture_applied += 1
            changed = True

        if not changed:
            continue
        new_data = compress(bytes(add), bits_per_unit=16, window_limit=256)
        if decompress(new_data) != bytes(add):
            print(f"error: LZS roundtrip failed for {paz_name}", file=sys.stderr)
            return 5
        size = end - start
        if len(new_data) <= size:
            raw[start:end] = new_data + b"\x00" * (size - len(new_data))
        else:
            new_start = (len(raw) + 3) & ~3
            raw.extend(b"\x00" * (new_start - len(raw)))
            raw.extend(new_data)
            struct.pack_into("<I", raw, fat_offset + file_id * 8, new_start)
            struct.pack_into("<I", raw, fat_offset + file_id * 8 + 4, new_start + len(new_data))
            appended += 1
        files_patched += 1

    if appended:
        finalize_rom_header(raw)

    story_path = data_dir / "story-edited.jsonl"
    story_blocks = 0
    story_members = 0
    story_errors = 0
    story_appended = False
    if story_path.is_file():
        try:
            groups = load_story_override(story_path)
            member_blocks = None
            meta_path = data_dir / "story-edited-meta.json"
            if meta_path.is_file():
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                raw_counts = meta.get("member_blocks")
                if isinstance(raw_counts, dict) and raw_counts:
                    member_blocks = {
                        str(key): int(value) for key, value in raw_counts.items()
                    }
            paz_file_ids: dict[str, int] = {}
            for entry in patches["files"]:
                paz_file_ids.setdefault(str(entry["paz"]), int(entry["file_id"]))
            (
                story_blocks,
                story_members,
                story_errors,
                story_appended,
            ) = apply_story_phase(raw, groups, paz_file_ids, member_blocks)
        except (StoryError, OSError, TypeError, ValueError, KeyError) as error:
            story_errors += 1
            print(f"warning: story override: {error}", file=sys.stderr)
    if story_appended:
        finalize_rom_header(raw)

    out_path = Path(args.out) if args.out else rom_path.with_name(rom_path.stem + ".en.nds")
    out_path.write_bytes(bytes(raw))

    print(f"ROM:       {rom_path}")
    print(f"Output:    {out_path} ({len(raw)} bytes)")
    print(f"Patched:   {patched} strings in {files_patched} archives"
          + (f" ({appended} appended)" if appended else ""))
    print(f"Texture patches applied: {texture_applied}/{texture_total}"
          + (f" ({texture_missing} missing)" if texture_missing else ""))
    if story_path.is_file():
        print(f"Story:     {story_blocks} blocks in {story_members} members"
              + (f" ({story_errors} errors)" if story_errors else ""))
    print(
        f"Missing:   {missing} | overflows: {overflows} | non-ASCII: {non_ascii}"
        + (f" | archive errors: {archive_errors}" if archive_errors else "")
    )
    for line in details:
        print(f"  {line}")
    if args.strict and (
        missing
        or overflows
        or non_ascii
        or texture_missing
        or archive_errors
        or story_errors
    ):
        print("strict mode: incomplete translation", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
