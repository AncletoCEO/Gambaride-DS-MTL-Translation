"""Manifest construction and I/O."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

from .rom import Rom, RomFile
from .scanner import StringHit


def tm_key(text: str) -> str:
    return "sha1:" + hashlib.sha1(text.encode("utf-8")).hexdigest()


def top_directory(name: str | None) -> str:
    if not name:
        return "(unnamed)"
    parts = name.split("/")
    if len(parts) > 1 and parts[0] == "_Data":
        return parts[1]
    return parts[0]


def build_manifest(
    rom: Rom,
    hits_by_file: Iterable[tuple[RomFile, list[StringHit]]],
    *,
    source_lang: str = "ja",
    target_lang: str = "en",
    scan_settings: dict[str, object] | None = None,
) -> dict[str, object]:
    """Create the manifest dict from scanned files.

    IDs are assigned deterministically after sorting by file path and offset.
    """
    grouped = sorted(
        ((rom_file, hits) for rom_file, hits in hits_by_file if hits),
        key=lambda item: (item[0].name or "", item[0].id),
    )

    strings: list[dict[str, object]] = []
    by_directory: Counter[str] = Counter()
    files_with_text = 0
    total_chars = 0

    for rom_file, hits in grouped:
        files_with_text += 1
        by_directory[top_directory(rom_file.name)] += len(hits)
        for hit in sorted(hits, key=lambda item: item.file_offset):
            total_chars += hit.char_count
            strings.append(
                {
                    "id": len(strings),
                    "tm_key": tm_key(hit.text),
                    "file": rom_file.name or f"(id:{rom_file.id})",
                    "file_id": rom_file.id,
                    "file_offset": hit.file_offset,
                    "rom_offset": rom_file.start + hit.file_offset + 1,
                    "prefix_offset": rom_file.start + hit.file_offset,
                    "byte_len": hit.byte_len,
                    "char_count": hit.char_count,
                    "jp_count": hit.jp_count,
                    "ascii_count": hit.ascii_count,
                    "original": hit.text,
                    "control_tokens": [],
                }
            )

    unique = {entry["tm_key"] for entry in strings}
    return {
        "schema": 1,
        "game": rom.summary(),
        "source_lang": source_lang,
        "target_lang": target_lang,
        "encoding": "shift_jis",
        "scan_settings": scan_settings or {},
        "counts": {
            "total_strings": len(strings),
            "total_chars": total_chars,
            "unique_strings": len(unique),
            "duplicate_instances": len(strings) - len(unique),
            "files_with_text": files_with_text,
            "by_directory": dict(sorted(by_directory.items(), key=lambda item: (-item[1], item[0]))),
        },
        "strings": strings,
    }


def write_manifest(path: str | Path, manifest: dict[str, object]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def load_manifest(path: str | Path) -> dict[str, object]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def group_by_file(manifest: dict[str, object]) -> dict[str, list[dict[str, object]]]:
    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for entry in manifest["strings"]:  # type: ignore[index]
        grouped[str(entry["file"])].append(entry)
    for entries in grouped.values():
        entries.sort(key=lambda item: int(item["file_offset"]))
    return dict(grouped)


def manifest_range(entry: dict[str, object]) -> tuple[int, int]:
    start = int(entry["rom_offset"])
    return start, start + int(entry["byte_len"])
