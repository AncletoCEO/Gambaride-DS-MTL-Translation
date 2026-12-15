"""Menu texture edits: redraw labels with the game font and export byte patches."""

from __future__ import annotations

import json
from pathlib import Path

from .font import load_font, stamp_text
from .paz.add import read_member
from .paz.ganbaride import iter_paz_archives
from .rom import Rom
from .tex import fill_rect, parse, replace_pixels

# (x, y, width, height, English text) on ycard.paz/menu_card.tex
MENU_CARD_LABELS: list[tuple[int, int, int, int, str]] = [
    (8, 1, 43, 15, "CARD"),
    (56, 1, 71, 15, "EDIT"),
    (128, 1, 128, 15, "TRADE SELECT"),
    (0, 48, 67, 15, "BINDER"),
    (152, 48, 67, 15, "FAVES"),
    (0, 65, 72, 14, "OTHER"),
    (160, 64, 96, 15, "SET 7 8 9"),
    (0, 80, 93, 15, "SET1 CARDS"),
    (96, 80, 160, 15, "SET 2 3 4 5 6"),
    (1, 96, 90, 15, "ALL CARDS"),
    (137, 97, 105, 14, "TOY CARDS"),
    (0, 107, 100, 15, "JUMBO"),
    (130, 110, 60, 14, "NEW"),
    (200, 107, 50, 15, "SEND"),
    (4, 130, 43, 14, "TRADE"),
    (64, 130, 32, 14, "DEL"),
    (100, 130, 42, 14, "OK"),
    (100, 146, 42, 14, "REG"),
]


BUTTON3D_LINES: list[tuple[int, int, int, int, str]] = [
    (0, 96, 256, 16, "Choose your card, read the"),
    (0, 112, 256, 16, "enemy team, and win the battle!"),
]

MES_TRADE_LABELS: list[tuple[int, int, int, int, str]] = [
    (1, 33, 144, 15, "Use this card?"),
    (160, 33, 62, 15, "FAVES"),
    (0, 48, 142, 15, "Waiting for rival"),
    (153, 48, 49, 15, "Card"),
    (0, 65, 154, 15, "Trade this card?"),
    (176, 65, 75, 15, "SENT!"),
    (1, 80, 249, 15, "Trade done! You own this card!"),
]


def edit_menu_card(data: bytes, font) -> bytes:
    texture = parse(data)
    pixels = bytearray(texture.pixels)
    for x, y, width, height, text in MENU_CARD_LABELS:
        fill_rect(pixels, texture, x, y, width, height, 0)
        stamp_text(pixels, texture, font, text, x + 1, y, 15)
    return replace_pixels(data, bytes(pixels))


def edit_button3d(data: bytes, font) -> bytes:
    texture = parse(data)
    pixels = bytearray(texture.pixels)
    for x, y, width, height, text in BUTTON3D_LINES:
        fill_rect(pixels, texture, x, y, width, height, 0)
        stamp_text(pixels, texture, font, text, (texture.width - len(text) * 8) // 2, y, 15)
    return replace_pixels(data, bytes(pixels))


def edit_mes_trade(data: bytes, font) -> bytes:
    texture = parse(data)
    pixels = bytearray(texture.pixels)
    for x, y, width, height, text in MES_TRADE_LABELS:
        fill_rect(pixels, texture, x, y, width, height, 0)
        stamp_text(pixels, texture, font, text, x + 1, y, 15)
    return replace_pixels(data, bytes(pixels))


def build_texture_patches(rom: Rom) -> dict[str, object]:
    from .fontpatch import build_font_patches

    font = load_font(rom)
    patches: list[dict[str, object]] = list(build_font_patches(rom))
    for rom_file, add_data, members in iter_paz_archives(rom):
        targets = []
        if "menu_card.tex" in members:
            targets.append(("menu_card.tex", edit_menu_card))
        if "button3D.tex" in members:
            targets.append(("button3D.tex", edit_button3d))
        if "mes_trade.tex" in members:
            targets.append(("mes_trade.tex", edit_mes_trade))
        for member, editor in targets:
            original = read_member(add_data, member)
            edited = editor(original, font)
            diff = [[index, value] for index, value in enumerate(edited) if value != original[index]]
            patches.append(
                {
                    "paz": rom_file.name,
                    "file_id": rom_file.id,
                    "member": member,
                    "bytes": diff,
                }
            )
    return {"schema": 1, "patches": patches}


def write_texture_patches(rom: Rom, path: str | Path) -> dict[str, object]:
    document = build_texture_patches(rom)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    return document
