"""Ganbaride text extraction and injection (LZS + ADD)."""

from __future__ import annotations

import hashlib
import json
import re
import struct
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from ..manifest import tm_key
from ..rom import Rom
from ..scanner import is_halfwidth_katakana, scan_marker_nul, scan_raw_japanese
from ..textfmt import FULLWIDTH_SPACE, fit_fullwidth
from ..translations import Translation, index_translations
from .add import parse, read_member, write_member
from .lzs import compress, decompress

TEXT_MEMBERS = {"adv_fixed.bin", "RiderName.bin", "CardComment.bin"}
ADT_MEMBER_RE = re.compile(r"^adt_(?:pg|\d+)\.bin$")
ADT_MARKER = b"\x60\xfe\xfe"


def member_format(name: str) -> str:
    return "marker+nul" if ADT_MEMBER_RE.match(name) else "raw"


def is_text_member(name: str) -> bool:
    return name in TEXT_MEMBERS or bool(ADT_MEMBER_RE.match(name))


def _encode_payload(
    entry: dict[str, object], text: str, byte_len: int
) -> tuple[bytes | None, str]:
    """Encode a translation for one manifest entry.

    ``marker+nul`` entries use the full-width story encoding; other members use
    ASCII. Returns ``(payload, error)`` where error is ``""``, ``overflow`` or
    ``non_ascii``.
    """
    if entry.get("format") == "marker+nul":
        converted = fit_fullwidth(text, byte_len)
        try:
            encoded = converted.encode("shift_jis")
        except UnicodeEncodeError:
            return None, "non_ascii"
        if len(encoded) % 2:
            encoded += b" "
        if len(encoded) > byte_len:
            return None, "overflow"
        pad = byte_len - len(encoded)
        payload = encoded + FULLWIDTH_SPACE.encode("shift_jis") * (pad // 2)
        if pad % 2:
            payload += b" "
        return payload, ""

    try:
        encoded = text.encode("ascii")
    except UnicodeEncodeError:
        return None, "non_ascii"
    if len(encoded) > byte_len:
        return None, "overflow"
    return encoded + b" " * (byte_len - len(encoded)), ""


def _u32(data: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def _align(value: int, alignment: int = 4) -> int:
    return (value + alignment - 1) & ~(alignment - 1)


def _text_hits(data: bytes) -> list[tuple[int, int, str]]:
    hits = []
    for hit in scan_raw_japanese(data, min_chars=4):
        text = hit.text
        if any(is_halfwidth_katakana(ch) for ch in text):
            continue
        if any(ord(ch) < 0x20 for ch in text):
            continue
        hits.append((hit.file_offset, hit.byte_len, text))
    return hits


def _marker_hits(data: bytes, min_chars: int = 2) -> list[tuple[int, int, str, int]]:
    hits = []
    for hit in scan_marker_nul(data, marker=ADT_MARKER, min_chars=min_chars):
        if any(is_halfwidth_katakana(ch) for ch in hit.text):
            continue
        hits.append((hit.file_offset, hit.byte_len, hit.text, hit.prefix_offset))
    return hits


def iter_paz_archives(rom: Rom):
    """Yield ``(rom_file, add_data, members)`` for every decodable ``.paz``."""
    for rom_file in rom.files():
        if not rom_file.name or not rom_file.name.endswith(".paz"):
            continue
        try:
            add_data = decompress(rom.read_file(rom_file))
            members = {entry.name: entry for entry in parse(add_data)}
        except Exception:
            continue
        yield rom_file, add_data, members


def _paz_text_archives(rom: Rom) -> list[tuple[object, bytes, list]]:
    archives = []
    for rom_file, add_data, members in iter_paz_archives(rom):
        if not any(is_text_member(name) for name in members):
            continue
        archives.append((rom_file, add_data, members))
    return archives


def extract_manifest(
    rom: Rom,
    *,
    min_chars: int = 4,
    include_adt: bool = True,
) -> dict[str, object]:
    strings: list[dict[str, object]] = []
    copies: list[dict[str, object]] = []
    seen: dict[str, int] = {}

    for rom_file, add_data, members in _paz_text_archives(rom):
        text_members = [
            name
            for name in members
            if is_text_member(name) and (include_adt or not ADT_MEMBER_RE.match(name))
        ]
        for member_name in sorted(text_members):
            data = read_member(add_data, member_name)
            member_hash = hashlib.sha1(data).hexdigest()
            fmt = member_format(member_name)
            if fmt == "marker+nul":
                raw_hits = [
                    (offset, byte_len, text, prefix)
                    for offset, byte_len, text, prefix in _marker_hits(data)
                ]
            else:
                raw_hits = [
                    (offset, byte_len, text, 0)
                    for offset, byte_len, text in _text_hits(data)
                ]
            for offset, byte_len, text, prefix in raw_hits:
                key = tm_key(text)
                if key not in seen:
                    seen[key] = len(strings)
                    strings.append(
                        {
                            "id": len(strings),
                            "tm_key": key,
                            "file": f"{rom_file.name}/{member_name}",
                            "format": fmt,
                            "file_offset": offset,
                            "prefix_offset": prefix,
                            "rom_offset": 0,
                            "byte_len": byte_len,
                            "char_count": len(text),
                            "jp_count": len(text),
                            "ascii_count": 0,
                            "original": text,
                            "control_tokens": [],
                        }
                    )
                copies.append(
                    {
                        "tm_key": key,
                        "paz": rom_file.name,
                        "paz_file_id": rom_file.id,
                        "member": member_name,
                        "member_offset": offset,
                        "prefix_offset": prefix,
                        "format": fmt,
                        "byte_len": byte_len,
                        "member_sha1": member_hash,
                    }
                )

    by_member: dict[str, int] = defaultdict(int)
    by_format: dict[str, int] = defaultdict(int)
    for copy in copies:
        by_member[copy["member"]] += 1
        by_format[str(copy["format"])] += 1
    return {
        "schema": 2,
        "game": rom.summary(),
        "source_lang": "ja",
        "target_lang": "en",
        "encoding": "shift_jis",
        "format": "lzs+add",
        "scan_settings": {"min_chars": min_chars, "include_adt": include_adt},
        "counts": {
            "total_strings": len(strings),
            "total_chars": sum(len(str(entry["original"])) for entry in strings),
            "unique_strings": len(strings),
            "copies": len(copies),
            "by_member": dict(by_member),
            "by_format": dict(by_format),
        },
        "strings": strings,
        "copies": copies,
    }


def _fat_entry(rom_bytes: bytearray, file_id: int) -> tuple[int, int]:
    fat_offset = _u32(rom_bytes, 0x48)
    return _u32(rom_bytes, fat_offset + file_id * 8), _u32(
        rom_bytes, fat_offset + file_id * 8 + 4
    )


def _set_fat_entry(rom_bytes: bytearray, file_id: int, start: int, end: int) -> None:
    fat_offset = _u32(rom_bytes, 0x48)
    struct.pack_into("<I", rom_bytes, fat_offset + file_id * 8, start)
    struct.pack_into("<I", rom_bytes, fat_offset + file_id * 8 + 4, end)


def inject(
    rom: Rom,
    manifest: dict[str, object],
    translations: Iterable[Translation],
    *,
    strict: bool = True,
) -> tuple[bytes, dict[str, object]]:
    translation_list = list(translations)
    by_id, by_key = index_translations(translation_list)
    copies: list[dict[str, object]] = list(manifest.get("copies", []))  # type: ignore[arg-type]
    strings: dict[int, dict[str, object]] = {
        int(entry["id"]): entry for entry in manifest.get("strings", [])  # type: ignore[union-attr]
    }
    key_to_id = {entry["tm_key"]: int(entry["id"]) for entry in strings.values()}

    missing: list[str] = []
    overflows: list[dict[str, object]] = []
    non_ascii: list[dict[str, object]] = []

    resolved: dict[str, bytes | None] = {}
    for key, entry_id in key_to_id.items():
        candidate = by_key.get(key) or by_id.get(entry_id)
        entry = strings[entry_id]
        if candidate is None:
            missing.append(str(entry["original"]))
            resolved[key] = None
            continue
        if candidate.status == "skip":
            resolved[key] = None
            continue
        byte_len = int(entry["byte_len"])
        payload, error = _encode_payload(entry, candidate.translation, byte_len)
        if error == "non_ascii":
            non_ascii.append({"id": entry_id, "translation": candidate.translation})
            resolved[key] = None
            continue
        if error == "overflow":
            overflows.append(
                {
                    "id": entry_id,
                    "translation": candidate.translation,
                    "available": byte_len,
                    "required": len(candidate.translation),
                }
            )
            resolved[key] = None
            continue
        resolved[key] = payload

    if strict and (missing or overflows or non_ascii):
        raise ValueError(
            f"Ganbaride injection blocked: {len(missing)} missing, "
            f"{len(overflows)} overflows, {len(non_ascii)} non-ASCII"
        )

    by_paz: dict[str, list[dict[str, object]]] = defaultdict(list)
    for copy in copies:
        by_paz[str(copy["paz"])].append(copy)

    rom_bytes = bytearray(rom.raw)
    report_paz: list[dict[str, object]] = []
    patched_strings = 0

    for paz_name, entries in by_paz.items():
        rom_file = rom.file_by_name(paz_name)
        original = rom.read_file(rom_file)
        add_data = bytearray(decompress(original))
        by_member: dict[str, list[dict[str, object]]] = defaultdict(list)
        for entry in entries:
            by_member[str(entry["member"])].append(entry)
        changed = 0
        for member_name, member_entries in by_member.items():
            member_data = bytearray(read_member(add_data, member_name))
            for entry in member_entries:
                payload = resolved.get(str(entry["tm_key"]))
                if payload is None:
                    continue
                offset = int(entry["member_offset"])
                byte_len = int(entry["byte_len"])
                if entry.get("format") == "marker+nul":
                    prefix = int(entry.get("prefix_offset", offset - 3))
                    if bytes(member_data[prefix : prefix + 3]) != ADT_MARKER:
                        raise RuntimeError(
                            f"Marker mismatch in {paz_name}/{member_name} at {offset:#x}"
                        )
                member_data[offset : offset + byte_len] = payload
                changed += 1
                patched_strings += 1
            write_member(add_data, member_name, bytes(member_data))

        if changed == 0:
            continue

        new_compressed = compress(bytes(add_data), bits_per_unit=16, window_limit=256)
        if decompress(new_compressed) != bytes(add_data):
            raise RuntimeError(f"LZS roundtrip failed for {paz_name}")

        original_size = rom_file.size
        if len(new_compressed) <= original_size:
            rom_bytes[rom_file.start : rom_file.start + original_size] = (
                new_compressed + b"\x00" * (original_size - len(new_compressed))
            )
            new_start = rom_file.start
            new_end = rom_file.end
            appended = False
        else:
            new_start = _align(len(rom_bytes), 4)
            rom_bytes.extend(b"\x00" * (new_start - len(rom_bytes)))
            rom_bytes.extend(new_compressed)
            new_end = new_start + len(new_compressed)
            _set_fat_entry(rom_bytes, rom_file.id, new_start, new_end)
            appended = True

        report_paz.append(
            {
                "paz": paz_name,
                "member_patches": changed,
                "old_compressed": original_size,
                "new_compressed": len(new_compressed),
                "appended": appended,
                "start": new_start,
                "end": new_end,
            }
        )

    report = {
        "ok": True,
        "total_unique": len(strings),
        "patched_instances": patched_strings,
        "missing": missing,
        "overflows": overflows,
        "non_ascii": non_ascii,
        "paz": report_paz,
        "rom_size_in": len(rom.raw),
        "rom_size_out": len(rom_bytes),
    }
    return bytes(rom_bytes), report


def inject_rebuild(
    rom: Rom,
    manifest: dict[str, object],
    translations: Iterable[Translation],
    out_path: str | Path,
    *,
    strict: bool = True,
) -> dict[str, object]:
    """Patch ADD members, recompress, and rebuild the Nitro FS with ndspy."""
    translation_list = list(translations)
    by_id, by_key = index_translations(translation_list)
    copies: list[dict[str, object]] = list(manifest.get("copies", []))  # type: ignore[arg-type]
    strings: dict[int, dict[str, object]] = {
        int(entry["id"]): entry for entry in manifest.get("strings", [])  # type: ignore[union-attr]
    }
    key_to_id = {entry["tm_key"]: int(entry["id"]) for entry in strings.values()}

    resolved: dict[str, bytes | None] = {}
    missing: list[str] = []
    overflows: list[dict[str, object]] = []
    non_ascii: list[dict[str, object]] = []
    for key, entry_id in key_to_id.items():
        candidate = by_key.get(key) or by_id.get(entry_id)
        entry = strings[entry_id]
        if candidate is None:
            missing.append(str(entry["original"]))
            resolved[key] = None
            continue
        if candidate.status == "skip":
            resolved[key] = None
            continue
        byte_len = int(entry["byte_len"])
        payload, error = _encode_payload(entry, candidate.translation, byte_len)
        if error == "non_ascii":
            non_ascii.append({"id": entry_id, "translation": candidate.translation})
            resolved[key] = None
            continue
        if error == "overflow":
            overflows.append(
                {
                    "id": entry_id,
                    "translation": candidate.translation,
                    "available": byte_len,
                    "required": len(candidate.translation),
                }
            )
            resolved[key] = None
            continue
        resolved[key] = payload

    if strict and (missing or overflows or non_ascii):
        raise ValueError(
            f"Ganbaride injection blocked: {len(missing)} missing, "
            f"{len(overflows)} overflows, {len(non_ascii)} non-ASCII"
        )

    by_paz: dict[str, list[dict[str, object]]] = defaultdict(list)
    for copy in copies:
        by_paz[str(copy["paz"])].append(copy)

    report_paz: list[dict[str, object]] = []
    patched = 0
    for paz_name, entries in by_paz.items():
        rom_file = rom.file_by_name(paz_name)
        original = rom.read_file(rom_file)
        add_data = bytearray(decompress(original))
        by_member: dict[str, list[dict[str, object]]] = defaultdict(list)
        for entry in entries:
            by_member[str(entry["member"])].append(entry)
        changed = 0
        for member_name, member_entries in by_member.items():
            member_data = bytearray(read_member(add_data, member_name))
            for entry in member_entries:
                payload = resolved.get(str(entry["tm_key"]))
                if payload is None:
                    continue
                offset = int(entry["member_offset"])
                byte_len = int(entry["byte_len"])
                if entry.get("format") == "marker+nul":
                    prefix = int(entry.get("prefix_offset", offset - 3))
                    if bytes(member_data[prefix : prefix + 3]) != ADT_MARKER:
                        raise RuntimeError(
                            f"Marker mismatch in {paz_name}/{member_name} at {offset:#x}"
                        )
                member_data[offset : offset + byte_len] = payload
                changed += 1
                patched += 1
            write_member(add_data, member_name, bytes(member_data))
        if changed == 0:
            continue
        new_compressed = compress(bytes(add_data), bits_per_unit=16, window_limit=256)
        if decompress(new_compressed) != bytes(add_data):
            raise RuntimeError(f"LZS roundtrip failed for {paz_name}")
        rom.nds.setFileByName(paz_name, new_compressed)
        report_paz.append(
            {
                "paz": paz_name,
                "member_patches": changed,
                "old_compressed": rom_file.size,
                "new_compressed": len(new_compressed),
            }
        )

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rom.nds.saveToFile(str(out_path))
    written_size = out_path.stat().st_size
    target_size = len(rom.raw)
    padded = 0
    if written_size < target_size:
        padded = target_size - written_size
        with out_path.open("ab") as handle:
            handle.write(b"\x00" * padded)
    return {
        "ok": True,
        "total_unique": len(strings),
        "patched_instances": patched,
        "missing": missing,
        "overflows": overflows,
        "non_ascii": non_ascii,
        "paz": report_paz,
        "rom_size_in": len(rom.raw),
        "rom_size_out": out_path.stat().st_size,
        "padded_bytes": padded,
        "rebuilt": True,
    }


def write_manifest(path: str | Path, manifest: dict[str, object]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
