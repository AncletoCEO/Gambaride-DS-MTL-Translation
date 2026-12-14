"""UI asset discovery: dump ``tex\\0`` textures to PNG and build a catalog."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from ..rom import Rom
from ..tex import is_texture, parse, save_png
from .add import read_member
from .ganbaride import iter_paz_archives

DEFAULT_FILTER = re.compile(
    r"menu|title|btn|button|key_|mes_|err|option|select|confirm|back|window|cursor|"
    r"scan|trade|card_|logo|staff|result|pause|help|guide",
    re.IGNORECASE,
)


def dump_textures(
    rom: Rom,
    out_dir: str | Path,
    *,
    name_filter: re.Pattern[str] | None = DEFAULT_FILTER,
    paz_names: set[str] | None = None,
    max_assets: int | None = None,
) -> dict[str, object]:
    out_dir = Path(out_dir)
    entries: list[dict[str, object]] = []
    errors: list[dict[str, object]] = []

    for rom_file, add_data, members in iter_paz_archives(rom):
        if paz_names and rom_file.name not in paz_names:
            continue
        for member_name in sorted(members):
            if name_filter and not name_filter.search(member_name):
                continue
            try:
                data = read_member(add_data, member_name)
            except Exception as error:  # pragma: no cover - defensive
                errors.append({"paz": rom_file.name, "member": member_name, "error": str(error)})
                continue
            if not is_texture(data):
                continue
            try:
                texture = parse(data)
            except Exception as error:
                errors.append({"paz": rom_file.name, "member": member_name, "error": str(error)})
                continue
            png_name = f"{rom_file.name.replace('.paz', '')}__{member_name.replace('.', '_')}.png"
            save_png(data, out_dir / png_name)
            entries.append(
                {
                    "paz": rom_file.name,
                    "member": member_name,
                    "png": png_name,
                    "width": texture.width,
                    "height": texture.height,
                    "bpp": texture.bpp,
                    "palette_last": texture.palette_last,
                    "sha1": hashlib.sha1(data).hexdigest(),
                }
            )
            if max_assets and len(entries) >= max_assets:
                return {"assets": entries, "errors": errors}

    return {"assets": entries, "errors": errors}


def render_catalog_markdown(catalog: dict[str, object]) -> str:
    lines = [
        "# Catálogo de UI (assets gráficos)",
        "",
        "Assets de UI detectados y decodificados a PNG para traducción visual.",
        "Estado inicial: todos `pendiente`; cada etiqueta se redibuja y se reinserta.",
        "",
        "| PAZ | Member | Imagen | Tamaño | bpp | Estado |",
        "|-----|--------|--------|--------|-----|--------|",
    ]
    for entry in catalog.get("assets", []):  # type: ignore[union-attr]
        lines.append(
            f"| `{entry['paz']}` | `{entry['member']}` | `{entry['png']}` | "
            f"{entry['width']}x{entry['height']} | {entry['bpp']} | pendiente |"
        )
    errors = catalog.get("errors", [])  # type: ignore[union-attr]
    if errors:
        lines.extend(["", "## Errores de decode", ""])
        for error in errors:
            lines.append(f"- `{error['paz']}/{error['member']}`: {error['error']}")
    return "\n".join(lines) + "\n"
