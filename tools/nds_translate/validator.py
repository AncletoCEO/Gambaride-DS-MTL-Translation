"""Post-injection validation."""

from __future__ import annotations

import bisect
from pathlib import Path
from typing import Iterable

from .translations import Translation, index_translations


def _expected_bytes(
    entry: dict[str, object],
    by_id: dict[int, Translation],
    by_key: dict[str, Translation],
    original: bytes,
) -> tuple[bytes, str]:
    start = int(entry["rom_offset"])
    byte_len = int(entry["byte_len"])
    original_bytes = original[start : start + byte_len]
    candidate = by_key.get(str(entry["tm_key"])) or by_id.get(int(entry["id"]))
    if candidate is None or candidate.status == "skip" or not candidate.translation:
        return original_bytes, "original"
    encoded = candidate.translation.encode("ascii")
    return encoded + b" " * (byte_len - len(encoded)), "translation"


def _diff_ranges(original: bytes, final: bytes, chunk_size: int = 1 << 20) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    size = min(len(original), len(final))
    for base in range(0, size, chunk_size):
        end = min(base + chunk_size, size)
        if original[base:end] == final[base:end]:
            continue
        offset = base
        while offset < end:
            while offset < end and original[offset] == final[offset]:
                offset += 1
            if offset >= end:
                break
            start = offset
            while offset < end and original[offset] != final[offset]:
                offset += 1
            ranges.append((start, offset))
    return ranges


def validate(
    original: bytes,
    final: bytes,
    manifest: dict[str, object],
    translations: Iterable[Translation],
) -> dict[str, object]:
    translation_list = list(translations)
    by_id, by_key = index_translations(translation_list)
    strings: list[dict[str, object]] = list(manifest.get("strings", []))  # type: ignore[arg-type]

    issues: list[str] = []
    if len(original) != len(final):
        issues.append(f"size mismatch: {len(original)} != {len(final)}")
    if original[:0x200] != final[:0x200]:
        issues.append("NDS header changed")

    # The filesystem must be byte-identical: same FAT, same file boundaries.
    fat_offset = int.from_bytes(original[0x48:0x4C], "little")
    fat_size = int.from_bytes(original[0x4C:0x50], "little")
    fat_end = min(len(original), fat_offset + fat_size)
    if original[fat_offset:fat_end] != final[fat_offset:fat_end]:
        issues.append("FAT changed")

    mismatches: list[dict[str, object]] = []
    prefix_mismatches: list[dict[str, object]] = []
    expected_ranges: list[tuple[int, int]] = []
    for entry in strings:
        start = int(entry["rom_offset"])
        end = start + int(entry["byte_len"])
        expected_ranges.append((start, end))
        if start < 1 or end > len(final):
            mismatches.append({"id": entry["id"], "issue": "outside_rom", "start": start, "end": end})
            continue
        if final[start - 1] != int(entry["byte_len"]):
            prefix_mismatches.append(
                {
                    "id": entry["id"],
                    "prefix": final[start - 1],
                    "byte_len": entry["byte_len"],
                }
            )
        expected, source = _expected_bytes(entry, by_id, by_key, original)
        actual = final[start:end]
        if actual != expected:
            mismatches.append(
                {
                    "id": entry["id"],
                    "source": source,
                    "expected_hex": expected[:64].hex(),
                    "actual_hex": actual[:64].hex(),
                }
            )

    # All changed bytes must be inside one manifest range.
    expected_ranges.sort()
    merged_ranges: list[tuple[int, int]] = []
    for range_start, range_end in expected_ranges:
        if merged_ranges and range_start <= merged_ranges[-1][1]:
            merged_ranges[-1] = (merged_ranges[-1][0], max(merged_ranges[-1][1], range_end))
        else:
            merged_ranges.append((range_start, range_end))
    starts = [item[0] for item in merged_ranges]
    diff_ranges = _diff_ranges(original, final)
    out_of_manifest: list[tuple[int, int]] = []
    for start, end in diff_ranges:
        index = bisect.bisect_right(starts, start) - 1
        covered = False
        if index >= 0:
            range_start, range_end = merged_ranges[index]
            covered = range_start <= start and end <= range_end
        if not covered:
            out_of_manifest.append((start, end))

    changed_bytes = sum(end - start for start, end in diff_ranges)
    ok = not issues and not mismatches and not prefix_mismatches and not out_of_manifest

    return {
        "ok": ok,
        "issues": issues,
        "mismatches": mismatches,
        "prefix_mismatches": prefix_mismatches,
        "out_of_manifest": out_of_manifest,
        "changed_bytes": changed_bytes,
        "total_strings": len(strings),
        "validated_strings": len(strings) - len(mismatches),
    }


def load_bytes(path: str | Path) -> bytes:
    return Path(path).read_bytes()
