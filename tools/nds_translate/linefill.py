"""Page-aware story translation for Ganbaride.

The game renders every ``adt_*`` record as one dialogue line. Translating each
record in isolation produces chopped text, so this module groups the records of
a page, translates the joined page and then word-wraps the English text back
into the original per-line byte budgets.
"""

from __future__ import annotations

import json
import re
from collections import OrderedDict
from pathlib import Path
from typing import Iterable

from .mt_bulk import fit_budget, postprocess, translate_lines
from .paz.ganbaride import (
    ADT_MARKER,
    iter_paz_archives,
    member_format,
)
from .paz.add import read_member
from .rom import Rom
from .scanner import scan_marker_nul
from .textfmt import FULLWIDTH_SPACE, to_fullwidth
from .translations import Translation, index_translations, write_translations

PAGE_OPCODE = b"\x01\x60\xfe\xfe\x04"
MAX_GROUP_BYTES = 4000

GLOSSARY = {
    "Hiroto": "Hiroto",
    "Karen": "Karen",
    "Kenji": "Kenji",
    "Sara": "Sara",
    "Seraph": "Seraph",
    "Hades": "Doctor Hades",
    "DOLL": "DOLL",
    "Ganbaride": "Ganbaride",
    "Ganbarider": "Ganbarider",
    "Bug": "Bug",
    "Rider Energy": "Rider Energy",
    "Hero Card": "Hero Card",
    "Special Card": "Special Card",
    "Gear": "Gear",
    "GP": "GP",
}


def _glossary_fix(text: str) -> str:
    replacements = {
        "Hiroto": "Hiroto",
        "hiroto": "Hiroto",
        "Karen": "Karen",
        "kenji": "Kenji",
        "Sara": "Sara",
        "Seraph": "Seraph",
        "DOLL": "DOLL",
        "doll": "DOLL",
        "Ganbaride": "Ganbaride",
        "Ganbaraido": "Ganbaride",
        "Hades": "Doctor Hades",
        "Bug": "Bug",
    }
    for wrong, right in replacements.items():
        if wrong == "Hades":
            text = re.sub(r"(?<!Doctor )\bHades\b", right, text)
        else:
            text = re.sub(rf"\b{re.escape(wrong)}\b", right, text)
    return text


def group_pages(rom: Rom) -> list[list[dict[str, object]]]:
    """Return dialogue pages, each a list of ``{key, text, budget}`` entries."""
    groups: list[list[dict[str, object]]] = []
    for rom_file, add_data, members in iter_paz_archives(rom):
        for member_name in sorted(members):
            if member_format(member_name) != "marker+nul":
                continue
            data = read_member(add_data, member_name)
            hits = scan_marker_nul(data, marker=ADT_MARKER)
            if not hits:
                continue
            current: list[dict[str, object]] = []
            previous_end = 0
            for hit in hits:
                gap = bytes(data[previous_end : hit.prefix_offset])
                entry = {
                    "key": f"{rom_file.name}/{member_name}@{hit.file_offset}",
                    "instance": f"{rom_file.name}|{member_name}|{hit.file_offset}",
                    "text": hit.text,
                    "budget": hit.byte_len,
                }
                page_break = PAGE_OPCODE in gap or len(gap) > MAX_GROUP_BYTES
                if page_break and current:
                    groups.append(current)
                    current = []
                current.append(entry)
                previous_end = hit.file_offset + hit.byte_len + 1
            if current:
                groups.append(current)
    return groups


def _wrap_fullwidth(text: str, budgets: list[int]) -> list[str]:
    words = [word for word in to_fullwidth(text).split(FULLWIDTH_SPACE) if word]
    lines: list[str] = []
    index = 0
    for position, budget in enumerate(budgets):
        capacity = max(1, budget // 2)
        current: list[str] = []
        while index < len(words):
            word = words[index]
            candidate = FULLWIDTH_SPACE.join(current + [word])
            if len(candidate) <= capacity:
                current.append(word)
                index += 1
                continue
            if not current:
                next_capacity = (
                    max(1, budgets[position + 1] // 2)
                    if position + 1 < len(budgets)
                    else 0
                )
                if len(word) <= next_capacity:
                    # Leave this line empty and keep the word intact on the next one.
                    break
                current.append(word[:capacity])
                words[index] = word[capacity:]
            break
        lines.append(FULLWIDTH_SPACE.join(current) if current else FULLWIDTH_SPACE)
    return lines


def _split_query(text: str, limit: int = 900) -> list[str]:
    """Split a page into translation-sized chunks without breaking words."""
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    current = ""
    for word in text.split(" "):
        candidate = f"{current} {word}".strip()
        if len(candidate) <= limit:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = word
    if current:
        chunks.append(current)
    return chunks


def fill_pages(
    rom: Rom,
    manifest: dict[str, object],
    existing: Iterable[Translation],
    out_path: str | Path,
    *,
    cache_path: str | Path | None = None,
    batch_size: int = 20,
    delay: float = 0.8,
    limit: int | None = None,
) -> dict[str, object]:
    _, by_key = index_translations(existing)
    groups = group_pages(rom)
    if limit:
        groups = groups[:limit]

    page_chunks: dict[str, list[str]] = {}
    for group in groups:
        joined = " ".join(str(entry["text"]) for entry in group)
        page_chunks.setdefault(joined, _split_query(joined))

    chunk_texts = list(dict.fromkeys(chunk for chunks in page_chunks.values() for chunk in chunks))
    translated_chunks = translate_lines(
        chunk_texts, batch_size=batch_size, delay=delay, cache_path=cache_path
    )
    translated = {
        joined: " ".join(translated_chunks[chunk] for chunk in chunks)
        for joined, chunks in page_chunks.items()
    }

    # Map every instance and every manifest key to its line translation.
    by_key_text: dict[str, str] = {}
    by_instance: dict[str, str] = {}
    by_original = {
        str(entry["original"]): str(entry["tm_key"]) for entry in manifest["strings"]
    }
    raw_keys = {
        str(copy["tm_key"])
        for copy in manifest.get("copies", [])
        if copy.get("format") != "marker+nul"
    }
    for group in groups:
        joined = " ".join(str(entry["text"]) for entry in group)
        english = _glossary_fix(postprocess(translated[joined]))
        budgets = [int(entry["budget"]) for entry in group]
        lines = _wrap_fullwidth(english, budgets)
        for entry, line in zip(group, lines):
            by_instance[str(entry["instance"])] = line
            key = by_original.get(str(entry["text"]))
            if key and key not in raw_keys:
                by_key_text.setdefault(key, line)

    translations: list[Translation] = []
    for entry in manifest["strings"]:
        key = str(entry["tm_key"])
        text = by_key_text.get(key)
        if text is None:
            candidate = by_key.get(key)
            if candidate is not None:
                translations.append(
                    Translation(
                        id=int(entry["id"]),
                        tm_key=key,
                        translation=candidate.translation,
                        status=candidate.status,
                        notes=candidate.notes,
                    )
                )
            continue
        translations.append(
            Translation(
                id=int(entry["id"]),
                tm_key=key,
                translation=text,
                status="reviewed",
                notes="page-aware machine draft",
            )
        )

    translations.sort(key=lambda item: item.id if item.id is not None else -1)
    write_translations(out_path, translations)

    instances_path = Path(out_path).parent / "instances.jsonl"
    with instances_path.open("w", encoding="utf-8", newline="\n") as handle:
        for instance, text in by_instance.items():
            handle.write(json.dumps({"i": instance, "t": text}, ensure_ascii=False) + "\n")

    return {
        "pages": len(groups),
        "story_keys": len(by_key_text),
        "instances": len(by_instance),
        "instances_path": str(instances_path),
        "written": len(translations),
    }
