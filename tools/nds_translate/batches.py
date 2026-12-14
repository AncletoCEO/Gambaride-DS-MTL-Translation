"""Translation batch creation.

Batches group consecutive strings from the same ROM file so the agent has scene
context and neighbouring lines. Each item carries its byte budget.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .glossary import DEFAULT_GLOSSARY


def _scene_name(file_name: str) -> str:
    name = file_name.rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[0]


def make_batches(
    manifest: dict[str, object],
    *,
    max_strings: int = 300,
    glossary: dict[str, str] | None = None,
    unique: bool = True,
) -> list[dict[str, object]]:
    glossary = dict(glossary or DEFAULT_GLOSSARY)
    strings: list[dict[str, object]] = list(manifest.get("strings", []))  # type: ignore[arg-type]

    # The manifest is sorted by file and offset. Keep a per-file list to build
    # prev/next context without scanning the whole manifest for every item.
    by_file: dict[str, list[dict[str, object]]] = {}
    for entry in strings:
        by_file.setdefault(str(entry["file"]), []).append(entry)
    for entries in by_file.values():
        entries.sort(key=lambda item: int(item["file_offset"]))

    if unique:
        seen: set[str] = set()
        iterable: list[dict[str, object]] = []
        for entry in strings:
            key = str(entry["tm_key"])
            if key in seen:
                continue
            seen.add(key)
            iterable.append(entry)
    else:
        iterable = strings

    batches: list[dict[str, object]] = []
    current: list[dict[str, object]] = []
    current_file: str | None = None

    def flush() -> None:
        nonlocal current, current_file
        if not current:
            return
        batch_id = f"b{len(batches) + 1:04d}"
        entries = by_file[current_file or ""]
        index_by_id = {int(entry["id"]): index for index, entry in enumerate(entries)}
        items: list[dict[str, object]] = []
        for entry in current:
            index = index_by_id.get(int(entry["id"]), 0)
            prev_text = entries[index - 1]["original"] if index > 0 else None
            next_text = entries[index + 1]["original"] if index + 1 < len(entries) else None
            items.append(
                {
                    "id": int(entry["id"]),
                    "tm_key": entry["tm_key"],
                    "original": entry["original"],
                    "budget_bytes": int(entry["byte_len"]),
                    "prev": prev_text,
                    "next": next_text,
                }
            )
        game = manifest.get("game", {})
        batches.append(
            {
                "batch_id": batch_id,
                "game": {
                    "title": game.get("title", ""),
                    "code": game.get("game_code", ""),
                },
                "source_lang": manifest.get("source_lang", "ja"),
                "target_lang": manifest.get("target_lang", "en"),
                "context": {
                    "file": current_file,
                    "scene": _scene_name(current_file or ""),
                },
                "glossary": glossary,
                "items": items,
            }
        )
        current = []

    for entry in iterable:
        file_name = str(entry["file"])
        if current and (current_file != file_name or len(current) >= max_strings):
            flush()
        current_file = file_name
        current.append(entry)
    flush()

    return batches


def write_batches(path: str | Path, batches: Iterable[dict[str, object]]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for batch in batches:
            handle.write(json.dumps(batch, ensure_ascii=False) + "\n")


def load_batches(path: str | Path) -> list[dict[str, object]]:
    batches: list[dict[str, object]] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                batches.append(json.loads(line))
    return batches


def batch_stats(batches: Iterable[dict[str, object]]) -> dict[str, int]:
    batch_list = list(batches)
    return {
        "batches": len(batch_list),
        "items": sum(len(batch.get("items", [])) for batch in batch_list),  # type: ignore[arg-type]
        "max_items": max((len(batch.get("items", [])) for batch in batch_list), default=0),  # type: ignore[arg-type]
    }
