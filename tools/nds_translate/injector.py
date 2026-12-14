"""In-place, same-byte-length ROM injection."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from .translations import Translation, index_translations


class InjectionError(RuntimeError):
    def __init__(self, message: str, report: dict[str, object]):
        super().__init__(message)
        self.report = report


def _resolve_entry(
    entry: dict[str, object],
    by_id: dict[int, Translation],
    by_key: dict[str, Translation],
) -> Translation | None:
    return by_key.get(str(entry["tm_key"])) or by_id.get(int(entry["id"]))


def inject(
    rom_bytes: bytes,
    manifest: dict[str, object],
    translations: Iterable[Translation],
    *,
    strict: bool = True,
    verify_sha1: bool = True,
) -> tuple[bytes, dict[str, object]]:
    """Patch translations into a copy of ``rom_bytes``.

    Every write is exactly ``byte_len`` bytes at ``rom_offset``. The length
    prefix and all neighbouring bytes are preserved.
    """
    translation_list = list(translations)
    by_id, by_key = index_translations(translation_list)
    strings: list[dict[str, object]] = list(manifest.get("strings", []))  # type: ignore[arg-type]

    expected_sha1 = str(manifest.get("game", {}).get("sha1", ""))  # type: ignore[union-attr]
    actual_sha1 = hashlib.sha1(rom_bytes).hexdigest()
    errors: list[dict[str, object]] = []
    if verify_sha1 and expected_sha1 and expected_sha1 != actual_sha1:
        errors.append(
            {
                "type": "rom_sha1_mismatch",
                "expected": expected_sha1,
                "actual": actual_sha1,
            }
        )

    # Preflight ranges and overlaps.
    ranges: list[tuple[int, int, dict[str, object]]] = []
    for entry in strings:
        start = int(entry["rom_offset"])
        end = start + int(entry["byte_len"])
        if start < 1 or end > len(rom_bytes):
            errors.append(
                {
                    "type": "range_outside_rom",
                    "id": entry["id"],
                    "start": start,
                    "end": end,
                    "rom_size": len(rom_bytes),
                }
            )
            continue
        if rom_bytes[start - 1] != int(entry["byte_len"]):
            errors.append(
                {
                    "type": "prefix_mismatch",
                    "id": entry["id"],
                    "prefix": rom_bytes[start - 1],
                    "byte_len": entry["byte_len"],
                }
            )
        ranges.append((start, end, entry))

    ranges.sort(key=lambda item: item[0])
    for (prev_start, prev_end, prev_entry), (start, _end, entry) in zip(ranges, ranges[1:]):
        if start < prev_end:
            errors.append(
                {
                    "type": "overlap",
                    "first_id": prev_entry["id"],
                    "second_id": entry["id"],
                    "first_range": [prev_start, prev_end],
                    "second_start": start,
                }
            )

    writes: list[tuple[int, bytes, dict[str, object]]] = []
    missing: list[int] = []
    skipped: list[int] = []
    overflows: list[dict[str, object]] = []
    non_ascii: list[dict[str, object]] = []
    files_changed: set[str] = set()

    for entry in strings:
        candidate = _resolve_entry(entry, by_id, by_key)
        if candidate is None:
            missing.append(int(entry["id"]))
            continue
        if candidate.status == "skip":
            skipped.append(int(entry["id"]))
            continue
        payload = candidate.translation
        if not payload:
            missing.append(int(entry["id"]))
            continue
        try:
            encoded = payload.encode("ascii")
        except UnicodeEncodeError:
            non_ascii.append({"id": entry["id"], "translation": payload})
            continue
        byte_len = int(entry["byte_len"])
        if len(encoded) > byte_len:
            overflows.append(
                {
                    "id": entry["id"],
                    "translation": payload,
                    "available": byte_len,
                    "required": len(encoded),
                }
            )
            continue
        padded = encoded + b" " * (byte_len - len(encoded))
        writes.append((int(entry["rom_offset"]), padded, entry))
        if entry.get("file"):
            files_changed.add(str(entry["file"]))

    blocking = bool(errors or overflows or non_ascii or (strict and missing))
    report: dict[str, object] = {
        "ok": not blocking,
        "strict": strict,
        "total_strings": len(strings),
        "written": len(writes) if not blocking else 0,
        "skipped": skipped,
        "missing": missing,
        "overflows": overflows,
        "non_ascii": non_ascii,
        "errors": errors,
        "files_changed": sorted(files_changed),
        "rom_sha1_in": actual_sha1,
    }

    if blocking:
        report["rom_sha1_out"] = None
        report["changed_bytes"] = 0
        raise InjectionError(
            "Injection blocked: "
            f"{len(errors)} range errors, {len(overflows)} overflows, "
            f"{len(non_ascii)} non-ASCII, {len(missing)} missing (strict={strict})",
            report,
        )

    output = bytearray(rom_bytes)
    changed_bytes = 0
    for start, padded, _entry in writes:
        output[start : start + len(padded)] = padded
        changed_bytes += len(padded)

    report["written"] = len(writes)
    report["changed_bytes"] = changed_bytes
    report["rom_sha1_out"] = hashlib.sha1(output).hexdigest()
    return bytes(output), report


def write_rom(path: str | Path, data: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
