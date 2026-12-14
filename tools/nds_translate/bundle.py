"""Build the compact data bundle consumed by the standalone ``translate.py``."""

from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

from .translations import Translation, index_translations


def build_bundle(
    manifest: dict[str, object],
    translations: list[Translation],
    out_dir: str | Path,
    *,
    instances_path: str | Path | None = None,
) -> dict[str, object]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    _, by_key = index_translations(translations)
    entries: "OrderedDict[str, dict[str, object]]" = OrderedDict()
    for copy in manifest.get("copies", []):  # type: ignore[union-attr]
        file_id = int(copy["paz_file_id"])
        entry = entries.get(str(file_id))
        if entry is None:
            entry = {
                "file_id": file_id,
                "paz": str(copy["paz"]),
                "members": {},
            }
            entries[str(file_id)] = entry
        members = entry["members"]
        member_name = str(copy["member"])
        patch = {
            "o": int(copy["member_offset"]),
            "l": int(copy["byte_len"]),
            "k": str(copy["tm_key"]),
            "i": f"{copy['paz']}|{copy['member']}|{int(copy['member_offset'])}",
        }
        if copy.get("format") == "marker+nul":
            patch["x"] = "marker"
            patch["p"] = int(copy.get("prefix_offset", int(copy["member_offset"]) - 3))
        members.setdefault(member_name, []).append(patch)  # type: ignore[union-attr]

    patch_doc = {
        "schema": 1,
        "game": manifest.get("game", {}),
        "files": list(entries.values()),
    }
    (out_dir / "patches.json").write_text(
        json.dumps(patch_doc, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )

    strings: list[dict[str, str]] = []
    for entry in manifest.get("strings", []):  # type: ignore[union-attr]
        key = str(entry["tm_key"])
        candidate = by_key.get(key)
        if candidate is None or candidate.status == "skip" or not candidate.translation:
            continue
        strings.append({"k": key, "t": candidate.translation})
    instances = 0
    content = "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in strings)
    if instances_path and Path(instances_path).is_file():
        instance_lines = Path(instances_path).read_text(encoding="utf-8")
        instances = sum(1 for line in instance_lines.splitlines() if line.strip())
        content += instance_lines
    (out_dir / "translations.jsonl").write_text(content, encoding="utf-8")

    return {
        "files": len(entries),
        "patches": sum(
            len(patches)
            for entry in entries.values()
            for patches in entry["members"].values()  # type: ignore[union-attr]
        ),
        "translations": len(strings),
        "instances": instances,
        "out_dir": str(out_dir),
    }
