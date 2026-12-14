"""Optional ds-translate ``.dstproj`` export and import."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .translations import Translation, index_translations


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t")


def _unescape(value: str) -> str:
    output: list[str] = []
    index = 0
    while index < len(value):
        char = value[index]
        if char == "\\" and index + 1 < len(value):
            index += 1
            code = value[index]
            if code == "n":
                output.append("\n")
            elif code == "t":
                output.append("\t")
            elif code == "\\":
                output.append("\\")
            else:
                output.append(code)
        else:
            output.append(char)
        index += 1
    return "".join(output)


def _status_code(status: str) -> int:
    return {"draft": 2, "reviewed": 3, "skip": 0}.get(status, 0)


def _status_name(code: int) -> str:
    return {3: "reviewed", 2: "draft", 1: "draft", 0: "draft"}.get(code, "draft")


def _chunk(entries: list[dict[str, object]], size: int) -> list[list[dict[str, object]]]:
    return [entries[index : index + size] for index in range(0, len(entries), size)]


def write_dstproj(
    path: str | Path,
    manifest: dict[str, object],
    translations: Iterable[Translation],
    *,
    glossary: dict[str, str] | None = None,
    rom_path: str | None = None,
    max_strings: int = 7500,
    context: str = "",
) -> list[Path]:
    """Write one or more ``.dstproj`` files and return their paths."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    by_id, by_key = index_translations(translations)
    game = manifest.get("game", {})  # type: ignore[assignment]
    entries: list[dict[str, object]] = list(manifest.get("strings", []))  # type: ignore[arg-type]
    chunks = _chunk(entries, max_strings)

    written: list[Path] = []
    for chunk_index, chunk in enumerate(chunks, start=1):
        if len(chunks) == 1:
            target = path
        else:
            target = path.with_name(f"{path.stem}-{chunk_index:02d}{path.suffix}")
        lines: list[str] = ["# DS Translate Project v1", "[meta]"]
        lines.append(f"rom_path={rom_path or game.get('path', '')}")
        lines.append(f"game_title={game.get('title', '')}")
        lines.append(f"game_code={game.get('game_code', '')}")
        lines.append("src_lang=jp")
        lines.append("dst_lang=English")
        lines.append("model=google/gemini-2.5-flash")
        lines.append(f"context={_escape(context)}")
        lines.append("tokens_used=0")
        lines.append("")
        lines.append("[glossary]")
        for original, translated in (glossary or {}).items():
            lines.append(f"{_escape(original)}\t{_escape(translated)}")
        lines.append("")
        lines.append("[strings]")
        for entry in chunk:
            entry_id = int(entry["id"])
            candidate = by_key.get(str(entry["tm_key"])) or by_id.get(entry_id)
            translation = candidate.translation if candidate else ""
            status = _status_code(candidate.status) if candidate else 0
            lines.append(
                "\t".join(
                    [
                        str(entry["rom_offset"]),
                        str(entry["byte_len"]),
                        str(status),
                        _escape(str(entry["original"])),
                        _escape(translation),
                    ]
                )
            )
        target.write_text("\n".join(lines) + "\n", encoding="utf-8")
        written.append(target)
    return written


def read_dstproj(path: str | Path) -> dict[str, object]:
    meta: dict[str, str] = {}
    glossary: list[tuple[str, str]] = []
    rows: list[dict[str, object]] = []
    section = ""
    for raw_line in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw_line.rstrip("\r\n")
        if not line or line.startswith("#"):
            continue
        if line in {"[meta]", "[glossary]", "[strings]"}:
            section = line.strip("[]")
            continue
        if section == "meta":
            if "=" in line:
                key, value = line.split("=", 1)
                meta[key] = _unescape(value)
        elif section == "glossary":
            parts = line.split("\t")
            if len(parts) >= 2:
                glossary.append((_unescape(parts[0]), _unescape(parts[1])))
        elif section == "strings":
            parts = line.split("\t")
            if len(parts) >= 5:
                rows.append(
                    {
                        "offset": int(parts[0]),
                        "length": int(parts[1]),
                        "status": int(parts[2]),
                        "original": _unescape(parts[3]),
                        "translation": _unescape(parts[4]),
                    }
                )
    return {"meta": meta, "glossary": glossary, "rows": rows}


def dstproj_to_translations(
    manifest: dict[str, object],
    project: dict[str, object],
) -> list[Translation]:
    """Convert ordered ``.dstproj`` rows into translation records."""
    rows: list[dict[str, object]] = list(project.get("rows", []))  # type: ignore[arg-type]
    entries: list[dict[str, object]] = list(manifest.get("strings", []))  # type: ignore[arg-type]
    if len(rows) != len(entries):
        raise ValueError(f"Project has {len(rows)} rows, manifest has {len(entries)} strings")
    translations: list[Translation] = []
    for entry, row in zip(entries, rows):
        if str(row["original"]) != str(entry["original"]):
            raise ValueError(
                f"Original mismatch at id {entry['id']}: "
                f"{row['original']!r} != {entry['original']!r}"
            )
        translations.append(
            Translation(
                id=int(entry["id"]),
                tm_key=str(entry["tm_key"]),
                translation=str(row["translation"]),
                status=_status_name(int(row["status"])),
            )
        )
    return translations
