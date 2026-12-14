#!/usr/bin/env python3
"""Kamen Rider Battle: Ganbaride (NDS) - English translation patcher.

Usage:
    python translate.py "5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J).nds"
    python translate.py <rom.nds> --out translated.nds [--strict]

The original ROM is never modified. Output is written next to the input as
``<name>.en.nds`` unless ``--out`` is given.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from collections import defaultdict
from pathlib import Path

SUPPORTED_SHA1 = "029acbe552a0354d7f7ee5778524f444813d6766"
MARKER = b"\x60\xfe\xfe"
FULLWIDTH_SPACE = "\u3000"

_PUNCTUATION = {
    ".": "\uff0e", ",": "\uff0c", "!": "\uff01", "?": "\uff1f", "-": "\u2212",
    "/": "\uff0f", "&": "\uff06", "+": "\uff0b", "(": "\uff08", ")": "\uff09",
    ":": "\u30fb", ";": "\u30fb", "'": "", '"': "", "%": "", "*": "", "#": "",
    "@": "", "[": "\uff08", "]": "\uff09", "{": "", "}": "", "<": "", ">": "",
    "=": "", "_": "", "\\": "", "|": "", "~": "", "^": "", "`": "",
}


def to_fullwidth(text: str) -> str:
    output = []
    for char in text:
        if char == " ":
            output.append(FULLWIDTH_SPACE)
        elif "A" <= char <= "Z":
            output.append(chr(0xFF21 + ord(char) - ord("A")))
        elif "a" <= char <= "z":
            output.append(chr(0xFF21 + ord(char) - ord("a")))
        elif "0" <= char <= "9":
            output.append(chr(0xFF10 + ord(char) - ord("0")))
        elif char in _PUNCTUATION:
            output.append(_PUNCTUATION[char])
        elif (
            0xFF01 <= ord(char) <= 0xFF5E
            or 0x3000 <= ord(char) <= 0x30FF
            or 0x4E00 <= ord(char) <= 0x9FFF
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


def load_data_dir() -> Path:
    base = Path(__file__).resolve().parent
    for candidate in (base / "data" / "ganbaride", base / "data"):
        if (candidate / "patches.json").is_file():
            return candidate
    raise SystemExit("data bundle not found: expected data/ganbaride/patches.json next to translate.py")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Patch Ganbaride (NDS) to English.")
    parser.add_argument("rom", help="input ROM (.nds)")
    parser.add_argument("--out", help="output ROM path")
    parser.add_argument("--strict", action="store_true", help="fail if any string is missing or overflows")
    args = parser.parse_args(argv)

    rom_path = Path(args.rom)
    if not rom_path.is_file():
        print(f"error: ROM not found: {rom_path}", file=sys.stderr)
        return 2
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
    missing = 0
    overflows = 0
    non_ascii = 0
    patched = 0
    files_patched = 0
    appended = 0
    details: list[str] = []

    for file_entry in patches["files"]:
        file_id = int(file_entry["file_id"])
        start = u32(raw, fat_offset + file_id * 8)
        end = u32(raw, fat_offset + file_id * 8 + 4)
        if start == 0 and end == 0:
            continue
        original = bytes(raw[start:end])
        try:
            add = bytearray(decompress(original))
            members = {name: (offset, size) for name, offset, size in parse_add(add)}
        except Exception as error:
            print(f"warning: cannot decode {file_entry['paz']}: {error}", file=sys.stderr)
            continue

        changed = False
        for member_name, patch_list in file_entry["members"].items():
            if member_name not in members:
                print(f"warning: {file_entry['paz']} has no member {member_name}", file=sys.stderr)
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
                continue
            member_offset, member_size = members[member_name]
            member_data = bytearray(add[member_offset : member_offset + member_size])
            for offset_in_member, value in entry["bytes"]:
                member_data[int(offset_in_member)] = int(value)
            add[member_offset : member_offset + member_size] = member_data
            changed = True

        if not changed:
            continue
        new_data = compress(bytes(add), bits_per_unit=16, window_limit=256)
        if decompress(new_data) != bytes(add):
            print(f"error: LZS roundtrip failed for {file_entry['paz']}", file=sys.stderr)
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
        # The header stores the device capacity (0x14) and the used size (0x80).
        capacity = u32(raw, 0x14)
        limit = 0x20000 << capacity
        while len(raw) > limit:
            capacity += 1
            limit = 0x20000 << capacity
            struct.pack_into("<I", raw, 0x14, capacity)
        if len(raw) < limit:
            raw.extend(b"\x00" * (limit - len(raw)))
        struct.pack_into("<I", raw, 0x80, len(raw))
        # Header checksum: CRC-16/ARC over 0x000..0x15D.
        crc = 0xFFFF
        for byte in raw[:0x15E]:
            crc ^= byte
            for _ in range(8):
                crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
        struct.pack_into("<H", raw, 0x15E, crc & 0xFFFF)

    out_path = Path(args.out) if args.out else rom_path.with_name(rom_path.stem + ".en.nds")
    out_path.write_bytes(bytes(raw))

    print(f"ROM:       {rom_path}")
    print(f"Output:    {out_path} ({len(raw)} bytes)")
    print(f"Patched:   {patched} strings in {files_patched} archives"
          + (f" ({appended} appended)" if appended else ""))
    print(f"Missing:   {missing} | overflows: {overflows} | non-ASCII: {non_ascii}")
    for line in details:
        print(f"  {line}")
    if args.strict and (missing or overflows or non_ascii):
        print("strict mode: incomplete translation", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
