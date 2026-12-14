"""Fill a Ganbaride manifest with machine-assisted English translations."""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from typing import Iterable

from .mt_bulk import fit_budget, translate_lines
from .translations import Translation, index_translations, write_translations


def _fits(text: str, budget: int) -> bool:
    try:
        return len(text.encode("ascii")) <= budget
    except UnicodeEncodeError:
        return False


def plan_fill(
    manifest: dict[str, object], existing: Iterable[Translation]
) -> tuple[list[Translation], list[dict[str, object]], dict[str, int]]:
    """Return (reused, pending, stats).

    ``pending`` items carry the ``tm_key``, the original text and the minimum byte
    budget across every copy of that text.
    """
    _, by_key = index_translations(existing)
    groups: "OrderedDict[str, dict[str, object]]" = OrderedDict()
    for entry in manifest.get("strings", []):  # type: ignore[union-attr]
        key = str(entry["tm_key"])
        budget = int(entry["byte_len"])
        group = groups.get(key)
        if group is None:
            groups[key] = {
                "tm_key": key,
                "original": str(entry["original"]),
                "budget": budget,
                "id": int(entry["id"]),
            }
        else:
            group["budget"] = min(int(group["budget"]), budget)
            group["id"] = min(int(group["id"]), int(entry["id"]))

    reused: list[Translation] = []
    pending: list[dict[str, object]] = []
    for key, group in groups.items():
        candidate = by_key.get(key)
        if (
            candidate is not None
            and candidate.status != "skip"
            and candidate.translation
            and _fits(candidate.translation, int(group["budget"]))
        ):
            reused.append(
                Translation(
                    id=int(group["id"]),
                    tm_key=key,
                    translation=candidate.translation,
                    status=candidate.status,
                    notes=candidate.notes,
                )
            )
        else:
            pending.append(group)

    stats = {
        "unique": len(groups),
        "reused": len(reused),
        "pending": len(pending),
    }
    return reused, pending, stats


def fill(
    manifest: dict[str, object],
    existing: Iterable[Translation],
    out_path: str | Path,
    *,
    cache_path: str | Path | None = None,
    limit: int | None = None,
    batch_size: int = 30,
    delay: float = 0.8,
    status: str = "reviewed",
    dry_run: bool = False,
) -> dict[str, object]:
    reused, pending, stats = plan_fill(manifest, existing)
    if limit:
        pending = pending[:limit]

    if dry_run or not pending:
        return {**stats, "translated": 0, "written": len(reused)}

    originals = [str(group["original"]) for group in pending]
    translated = translate_lines(
        originals, batch_size=batch_size, delay=delay, cache_path=cache_path
    )

    generated: list[Translation] = []
    retry: list[dict[str, object]] = []
    for group in pending:
        english = fit_budget(translated[str(group["original"])], int(group["budget"]))
        if not english:
            retry.append(group)
            continue
        generated.append(
            Translation(
                id=int(group["id"]),
                tm_key=str(group["tm_key"]),
                translation=english,
                status=status,
                notes="machine-assisted draft",
            )
        )

    # Some batches come back untranslated; retry those lines one by one.
    if retry:
        from . import mt_bulk

        for group in retry:
            original = str(group["original"])
            mt_bulk._CACHE.pop(original, None)
            single = mt_bulk.translate_lines(
                [original], batch_size=1, delay=max(delay, 1.0)
            )
            english = fit_budget(single[original], int(group["budget"]))
            generated.append(
                Translation(
                    id=int(group["id"]),
                    tm_key=str(group["tm_key"]),
                    translation=english,
                    status=status,
                    notes="machine-assisted draft (retry)",
                )
            )

    result = sorted(reused + generated, key=lambda item: item.id if item.id is not None else -1)
    write_translations(out_path, result)
    return {
        **stats,
        "translated": len(generated),
        "written": len(result),
    }
