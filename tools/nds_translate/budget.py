"""Translation budget analysis.

English is ASCII (one byte per character), while the Japanese originals use two
bytes per full-width character. Short strings therefore have the tightest budget.
"""

from __future__ import annotations

from collections import Counter
from typing import Iterable


def budget_report(manifest: dict[str, object]) -> dict[str, object]:
    seen: set[str] = set()
    unique: list[dict[str, object]] = []
    for entry in manifest.get("strings", []):  # type: ignore[union-attr]
        key = str(entry["tm_key"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(entry)

    buckets: Counter[str] = Counter()
    tight: list[dict[str, object]] = []
    for entry in unique:
        budget = int(entry["byte_len"])
        if budget <= 4:
            buckets["<=4"] += 1
        elif budget <= 8:
            buckets["5-8"] += 1
        elif budget <= 12:
            buckets["9-12"] += 1
        elif budget <= 16:
            buckets["13-16"] += 1
        elif budget <= 24:
            buckets["17-24"] += 1
        elif budget <= 32:
            buckets["25-32"] += 1
        else:
            buckets[">32"] += 1
        if budget <= 8:
            tight.append(
                {
                    "id": entry["id"],
                    "file": entry["file"],
                    "byte_len": budget,
                    "char_count": entry["char_count"],
                    "original": entry["original"],
                }
            )

    tight.sort(key=lambda item: (int(item["byte_len"]), str(item["file"]), int(item["id"])))
    return {
        "unique_strings": len(unique),
        "buckets": dict(buckets),
        "tight_count": len(tight),
        "tight": tight,
        "note": "Tight strings have 8 bytes or fewer, so the English translation must fit in that many ASCII characters.",
    }


def all_tight(manifests: Iterable[dict[str, object]]) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    for manifest in manifests:
        items.extend(budget_report(manifest)["tight"])  # type: ignore[arg-type]
    return items
