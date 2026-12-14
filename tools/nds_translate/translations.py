"""Translation records, memory lookup and coverage validation."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .textfmt import encode_entry

VALID_STATUSES = {"draft", "reviewed", "skip"}


@dataclass
class Translation:
    id: int | None
    tm_key: str | None
    translation: str
    status: str = "draft"
    notes: str = ""
    extra: dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        data: dict[str, object] = {
            "id": self.id,
            "tm_key": self.tm_key,
            "translation": self.translation,
            "status": self.status,
        }
        if self.notes:
            data["notes"] = self.notes
        data.update(self.extra)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Translation":
        known = {"id", "tm_key", "translation", "status", "notes"}
        extra = {key: value for key, value in data.items() if key not in known}
        return cls(
            id=int(data["id"]) if data.get("id") is not None else None,
            tm_key=str(data["tm_key"]) if data.get("tm_key") else None,
            translation=str(data.get("translation", "")),
            status=str(data.get("status", "draft")),
            notes=str(data.get("notes", "")),
            extra=extra,
        )


def write_translations(path: str | Path, translations: Iterable[Translation]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for translation in translations:
            handle.write(json.dumps(translation.to_dict(), ensure_ascii=False) + "\n")


def load_translations(path: str | Path) -> list[Translation]:
    translations: list[Translation] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                translations.append(Translation.from_dict(json.loads(line)))
    return translations


def index_translations(
    translations: Iterable[Translation],
) -> tuple[dict[int, Translation], dict[str, Translation]]:
    by_id: dict[int, Translation] = {}
    by_key: dict[str, Translation] = {}
    for translation in translations:
        if translation.id is not None:
            by_id[translation.id] = translation
        if translation.tm_key:
            by_key.setdefault(translation.tm_key, translation)
    return by_id, by_key


def resolve_translations(
    manifest: dict[str, object],
    translations: Iterable[Translation],
) -> dict[int, Translation | None]:
    """Return the translation selected for each manifest string id.

    ``None`` means the string must keep its original bytes (missing or skip).
    """
    by_id, by_key = index_translations(translations)
    resolved: dict[int, Translation | None] = {}
    for entry in manifest.get("strings", []):  # type: ignore[union-attr]
        entry_id = int(entry["id"])
        candidate = by_key.get(str(entry["tm_key"]))
        if candidate is None:
            candidate = by_id.get(entry_id)
        if candidate is None or candidate.status == "skip":
            resolved[entry_id] = None if candidate is None else candidate
        else:
            resolved[entry_id] = candidate
    return resolved


def coverage_report(
    manifest: dict[str, object],
    translations: Iterable[Translation],
) -> dict[str, object]:
    """Per-member coverage summary for manifests with a ``copies`` list."""
    translation_list = list(translations)
    by_id, by_key = index_translations(translation_list)
    copies_per_member: Counter[str] = Counter()
    for copy in manifest.get("copies", []):  # type: ignore[union-attr]
        copies_per_member[str(copy["member"])] += 1

    members: dict[str, dict[str, int]] = {}
    for entry in manifest.get("strings", []):  # type: ignore[union-attr]
        member = str(entry["file"]).rsplit("/", 1)[-1]
        stats = members.setdefault(
            member,
            {"unique": 0, "reviewed": 0, "draft": 0, "skipped": 0, "missing": 0, "overflow": 0},
        )
        stats["unique"] += 1
        candidate = by_key.get(str(entry["tm_key"])) or by_id.get(int(entry["id"]))
        if candidate is None or not candidate.translation:
            stats["missing"] += 1
            continue
        if candidate.status == "skip":
            stats["skipped"] += 1
            continue
        if candidate.status == "draft":
            stats["draft"] += 1
        else:
            stats["reviewed"] += 1
        try:
            _, error = encode_entry(entry, candidate.translation, int(entry["byte_len"]))
        except Exception:
            error = "overflow"
        if error:
            stats["overflow"] += 1

    for member, stats in members.items():
        stats["copies"] = copies_per_member.get(member, 0)
        done = stats["reviewed"] + stats["skipped"] - stats["overflow"]
        done = max(0, done)
        stats["percent"] = round(100 * done / stats["unique"], 1) if stats["unique"] else 100.0

    validation = validate_translations(manifest, translation_list)
    return {
        "ok": validation["ok"],
        "total_unique": sum(stats["unique"] for stats in members.values()),
        "total_copies": sum(copies_per_member.values()),
        "counts": validation["counts"],
        "members": dict(sorted(members.items(), key=lambda item: -item[1]["unique"])),
    }


def validate_translations(
    manifest: dict[str, object],
    translations: Iterable[Translation],
    *,
    require_reviewed: bool = False,
) -> dict[str, object]:
    translation_list = list(translations)
    by_id, by_key = index_translations(translation_list)
    string_ids = {int(entry["id"]) for entry in manifest.get("strings", [])}  # type: ignore[union-attr]
    key_to_translation: dict[str, Translation] = {}

    missing: list[int] = []
    overflows: list[dict[str, object]] = []
    non_ascii: list[dict[str, object]] = []
    invalid_status: list[dict[str, object]] = []
    skip_without_notes: list[int] = []
    conflicts: list[dict[str, object]] = []
    draft: list[int] = []
    reviewed: list[int] = []
    skipped: list[int] = []
    unknown_ids: list[int] = []

    for translation in translation_list:
        if translation.id is not None and translation.id not in string_ids:
            unknown_ids.append(translation.id)
        if translation.status not in VALID_STATUSES:
            invalid_status.append({"id": translation.id, "status": translation.status})
        if translation.status == "skip" and not translation.notes.strip():
            skip_without_notes.append(translation.id)  # type: ignore[arg-type]
        if translation.tm_key:
            previous = key_to_translation.get(translation.tm_key)
            if previous is not None and previous.translation != translation.translation:
                conflicts.append(
                    {
                        "tm_key": translation.tm_key,
                        "first": previous.translation,
                        "second": translation.translation,
                    }
                )
            else:
                key_to_translation[translation.tm_key] = translation

    for entry in manifest.get("strings", []):  # type: ignore[union-attr]
        entry_id = int(entry["id"])
        candidate = by_key.get(str(entry["tm_key"])) or by_id.get(entry_id)
        if candidate is None:
            missing.append(entry_id)
            continue
        if candidate.status == "skip":
            skipped.append(entry_id)
            continue
        if candidate.status == "draft":
            draft.append(entry_id)
        elif candidate.status == "reviewed":
            reviewed.append(entry_id)
        if not candidate.translation:
            missing.append(entry_id)
            continue
        payload = candidate.translation
        _, error = encode_entry(entry, payload, int(entry["byte_len"]))
        if error == "non_ascii":
            non_ascii.append({"id": entry_id, "translation": payload})
            continue
        if error == "overflow":
            overflows.append(
                {
                    "id": entry_id,
                    "translation": payload,
                    "available": int(entry["byte_len"]),
                    "required": len(payload),
                }
            )

    counts = Counter()
    if missing:
        counts["missing"] = len(missing)
    if overflows:
        counts["overflows"] = len(overflows)
    if non_ascii:
        counts["non_ascii"] = len(non_ascii)
    if invalid_status:
        counts["invalid_status"] = len(invalid_status)
    if conflicts:
        counts["conflicts"] = len(conflicts)
    if skip_without_notes:
        counts["skip_without_notes"] = len(skip_without_notes)
    if draft:
        counts["draft"] = len(draft)
    if reviewed:
        counts["reviewed"] = len(reviewed)
    if skipped:
        counts["skipped"] = len(skipped)
    if unknown_ids:
        counts["unknown_ids"] = len(unknown_ids)

    ok = not any(
        (
            missing,
            overflows,
            non_ascii,
            invalid_status,
            conflicts,
            skip_without_notes,
            unknown_ids,
        )
    )
    if require_reviewed and draft:
        ok = False

    return {
        "ok": ok,
        "counts": dict(counts),
        "total_strings": len(string_ids),
        "missing": missing,
        "overflows": overflows,
        "non_ascii": non_ascii,
        "invalid_status": invalid_status,
        "skip_without_notes": skip_without_notes,
        "conflicts": conflicts,
        "draft": draft,
        "reviewed": reviewed,
        "skipped": skipped,
        "unknown_ids": unknown_ids,
    }
