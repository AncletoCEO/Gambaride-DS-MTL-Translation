"""Deterministic, stratified audit samples."""

from __future__ import annotations

from collections import defaultdict


def top_directory(name: str) -> str:
    parts = name.split("/")
    return parts[1] if len(parts) > 1 and parts[0] == "_Data" else parts[0]


def audit_sample(manifest: dict[str, object], *, per_directory: int = 10) -> list[dict[str, object]]:
    seen: set[str] = set()
    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for entry in manifest.get("strings", []):  # type: ignore[union-attr]
        key = str(entry["tm_key"])
        if key in seen:
            continue
        seen.add(key)
        grouped[top_directory(str(entry["file"]))].append(entry)

    sample: list[dict[str, object]] = []
    for directory in sorted(grouped):
        items = grouped[directory]
        step = max(1, len(items) // per_directory)
        sample.extend(items[::step][:per_directory])
    return sample
