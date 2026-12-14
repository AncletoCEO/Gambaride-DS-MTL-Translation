"""Ingest simple ``id<TAB>translation`` files into translations.jsonl.

The agent can translate a batch by writing a small TSV; this helper copies the
``tm_key`` from the batch so duplicates elsewhere in the ROM resolve correctly.
"""

from __future__ import annotations

import json
from pathlib import Path

from .batches import load_batches
from .translations import Translation, write_translations


def read_tsv(path: str | Path) -> dict[int, str]:
    mapping: dict[int, str] = {}
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        if "\t" in line:
            id_text, translation = line.split("\t", 1)
        else:
            id_text, translation = line.split(None, 1)
        mapping[int(id_text.strip())] = translation.rstrip("\n")
    return mapping


def ingest(
    batches_path: str | Path,
    tsv_path: str | Path,
    out_path: str | Path,
    *,
    status: str = "reviewed",
    existing: str | Path | None = None,
) -> dict[str, object]:
    batches = load_batches(batches_path)
    items: dict[int, dict[str, object]] = {}
    for batch in batches:
        for item in batch.get("items", []):  # type: ignore[union-attr]
            items[int(item["id"])] = item

    new_mapping = read_tsv(tsv_path)
    unknown = sorted(set(new_mapping) - set(items))
    translations: list[Translation] = []
    if existing and Path(existing).is_file():
        from .translations import load_translations

        translations = load_translations(existing)

    existing_ids = {translation.id for translation in translations}
    added = 0
    for entry_id, translation in new_mapping.items():
        item = items.get(entry_id)
        if item is None:
            continue
        if entry_id in existing_ids:
            translations = [t for t in translations if t.id != entry_id]
        # A tm_key may have several ids (duplicates). Replace all of them so
        # a corrected translation wins over an older record.
        translations = [
            t for t in translations if t.tm_key != str(item["tm_key"])
        ]
        translations.append(
            Translation(
                id=entry_id,
                tm_key=str(item["tm_key"]),
                translation=translation,
                status=status,
            )
        )
        added += 1

    translations.sort(key=lambda item: item.id if item.id is not None else -1)
    write_translations(out_path, translations)
    return {
        "added": added,
        "total": len(translations),
        "unknown_ids": unknown,
        "missing_from_batch": len(items) - len(new_mapping),
    }
