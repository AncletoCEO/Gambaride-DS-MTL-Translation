"""Menu texture edits: redraw labels with the game font and export byte patches."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .font import load_font, load_nitro_font, stamp_text
from .paz.add import read_member
from .paz.ganbaride import iter_paz_archives
from .rom import Rom
from .tex import fill_rect, parse, parse_4bpp, replace_pixels, set_index
from .tutorial_edit import SCREEN_LINES as TUTORIAL_SCREENS
from .tutorial_edit import edit_tutorial_scr

# (x, y, width, height, English text) on ycard.paz/menu_card.tex
MENU_CARD_LABELS: list[tuple[int, int, int, int, str]] = [
    (8, 0, 48, 16, "CARD"),
    (56, 0, 72, 16, "EDIT"),
    (128, 0, 56, 16, "TRADE"),
    (184, 0, 56, 16, "SELECT"),
    (0, 48, 68, 16, "BINDER"),
    (72, 48, 80, 16, "HERO CARD"),
    (152, 48, 68, 16, "FAVES"),
    (0, 64, 72, 16, "OTHER"),
    (72, 64, 88, 16, "(SPECIAL)"),
    (160, 64, 96, 16, "SET 7 8 9"),
    (0, 80, 94, 16, "SET1 CARDS"),
    (96, 80, 160, 16, "SET 2 3 4 5 6"),
    (0, 96, 100, 16, "ALL CARDS"),
    (136, 96, 108, 16, "TOY CARDS"),
    (0, 112, 120, 16, "JUMBO CARD"),
    (120, 112, 72, 16, "NEW"),
    (224, 112, 32, 16, "SEND"),
    (0, 128, 50, 16, "TRADE"),
    (60, 128, 40, 16, "DEL"),
    (100, 128, 42, 16, "OK"),
    (100, 144, 42, 16, "REG"),
]

# Small 12px-high labels drawn with fonts.NFTR (proportional ASCII): (x, y, w, h, text)
MENU_CARD_SMALL_LABELS: list[tuple[int, int, int, int, str]] = [
    (96, 160, 36, 12, "NO."),
    (132, 160, 32, 12, "ATK"),
    (164, 160, 32, 12, "DEF"),
    (196, 160, 40, 12, "HP"),
    (96, 172, 32, 12, "FIN"),
    (128, 172, 29, 12, "ELM"),
    (100, 100, 36, 12, "SPEC"),
    (228, 172, 28, 12, "RID"),
    (96, 184, 36, 12, "CRIT"),
    (132, 184, 36, 12, "SWAP"),
    (168, 184, 28, 12, "DEL"),
    (196, 184, 28, 12, "ALL"),
    (224, 184, 32, 12, "RAR."),
    (16, 228, 28, 12, "MDL"),
    (44, 228, 36, 12, "REG"),
]

# Unreferenced Japanese label in the small-font strip (no spr3d quad uses it); clear it.
MENU_CARD_CLEAR_RECTS: list[tuple[int, int, int, int]] = [
    (165, 172, 61, 12),
]

MENU_CARD_SLICED_HEADER: tuple[list[tuple[int, int, int, int]], str] = (
    [(240, 0, 16, 16), (240, 16, 16, 16), (240, 32, 16, 16), (240, 48, 8, 16)],
    "SEND",
)


BUTTON3D_LINES: list[tuple[int, int, int, int, str]] = [
    (0, 96, 256, 16, "Choose your card, read the"),
    (0, 112, 256, 16, "enemy team, and win the battle!"),
]

# mes_trade.tex text rectangles (x, y, width, height) and their replacement strings
MES_TRADE_TEXTS: list[tuple[tuple[int, int, int], str]] = [
    # row y=0
    ((128, 0), "will be sent?"),
    # row y=16
    ((128, 16), "FAILED!"),
    # row y=32 (shared prefix x0..56 with the y=0 'will be sent?' row)
    ((22, 32), "Card "),
    ((56, 32), "OK to use?"),
    ((160, 32), "Faves"),
    # row y=48
    ((0, 48), "Waiting for rival..."),
    ((152, 48), "Cards"),
    # row y=64
    ((8, 64), "Trade "),
    ((48, 64), "this card?"),
    ((176, 64), "complete!"),
    # row y=80
    ((8, 80), "Trade "),
    ((48, 80), "was "),
    ((80, 80), "OK!"),
    ((112, 80), "same card already!"),
    # row y=96
    ((2, 96), "Binder"),
    ((68, 96), ":"),
    ((76, 96), "add"),
    ((104, 96), "card?"),
    ((152, 96), "NOT OK!"),
    ((224, 96), "ed!"),
    # row y=112
    ((72, 112), "ed?"),
    ((121, 112), " list is"),
    ((160, 112), " full!"),
]

MES_TRADE_RIGHT_TEXTS: list[tuple[int, int, str]] = [
    (71, 112, "card delet"),
]

# Record -> ordered text pieces with the blank pixel gap inserted before each piece.
# Rectangles are matched against the spr3d quads: (u, v, w, h).
MES_TRADE_LAYOUT: dict[int, list[tuple[tuple[int, int, int, int], int]]] = {
    1: [((0, 48, 152, 16), 0)],
    2: [((0, 64, 160, 16), 0)],
    3: [((0, 80, 112, 16), 0)],
    4: [((160, 32, 64, 16), 0), ((60, 96, 88, 16), 0)],
    5: [((160, 32, 64, 16), 0), ((60, 96, 44, 16), 0), ((224, 96, 32, 16), 2)],
    6: [((160, 32, 64, 16), 0), ((4, 112, 112, 16), 5)],
    7: [((160, 32, 64, 16), 0), ((0, 112, 72, 16), 5), ((224, 96, 32, 16), 2)],
    8: [((160, 32, 64, 16), 0), ((120, 112, 120, 16), 5)],
    9: [((160, 32, 64, 16), 0), ((60, 96, 12, 16), 0), ((112, 80, 144, 16), 5)],
    10: [((0, 32, 152, 16), 0)],
    12: [((0, 32, 56, 16), 0), ((128, 0, 104, 16), 5)],
    13: [((0, 64, 48, 16), 0), ((176, 64, 80, 16), 5)],
    14: [((0, 80, 48, 16), 0), ((128, 16, 128, 16), 5)],
    15: [((0, 80, 80, 16), 0), ((152, 96, 72, 16), 5)],
    16: [((152, 48, 52, 16), 0), ((160, 112, 80, 16), 5)],
}

# 4bpp banked textures: (line top y, fill x, fill width, bg index, color index, [(text, x, max_width)])
BUTTON3D_LINES: list[tuple[int, int, int, int, list[tuple[str, int, int]]]] = [
    (192, 240, 0, 15, [("Play Match", 1, 66), ("Buy a Card", 69, 95), ("Purchase", 166, 74)]),
    (208, 240, 0, 15, [("Hard", 2, 66), ("Normal", 69, 44), ("Easy", 114, 53), ("Game", 169, 71)]),
    (224, 224, 0, 15, [("Difficulty", 2, 53), ("Set opponent strength!", 57, 165)]),
    (240, 132, 0, 15, [("Choose difficulty", 1, 129)]),
]

ERR_CONNECT_TOP_BOX = (0, 32, 200, 15, 0, 15, (4, 31), "One moment...")
ERR_CONNECT_BOTTOM_BOX = (0, 47, 200, 17, 8, 15, (2, 47), "Lost connection to opponent!")

MENU_CARD2_LINES: list[tuple[int, int, int, int, int, int, tuple[str, int, int]]] = [
    (158, 128, 98, 16, 0, 15, ("Card not owned", 161, 93)),
    (203, 144, 53, 16, 0, 15, ("Owned", 204, 50)),
    (192, 160, 64, 16, 0, 15, ("Your Cards", 193, 62)),
    (179, 176, 77, 16, 0, 15, ("Rival's Cards", 181, 73)),
    (0, 192, 256, 16, 0, 15, ("Charge in! Watch your foe! Guard up!", 2, 252)),
    (0, 208, 224, 16, 0, 15, ("Blast the foe! Leave support to me!", 2, 220)),
    (154, 241, 22, 13, 0, 15, ("View", 154, 21)),
    (177, 241, 31, 13, 0, 15, ("Close", 177, 30)),
]

SELECT3D_LINES: list[tuple[int, int, int, int, int, int, tuple[str, int, int]]] = [
    (0, 40, 130, 15, 0, 15, ("Freeride Mode", 2, 126)),
    (0, 97, 130, 14, 0, 15, ("Not enough GP!", 2, 126)),
]

PHOTO_UP_LINES: list[tuple[int, int, int, int, int, int, tuple[str, int, int, int]]] = [
    (0, 32, 94, 15, 0, 15, ("MODEL VIEWER", 2, 30, 89)),
    (112, 34, 93, 12, 0, 15, ("SWITCH MOTION", 114, 32, 89)),
    (208, 34, 44, 12, 0, 15, ("ROTATE", 210, 32, 40)),
    (88, 50, 33, 12, 0, 15, ("BACK", 90, 48, 29)),
    (128, 50, 74, 12, 0, 15, ("VIEW RIDER", 130, 48, 70)),
    (88, 66, 52, 12, 0, 15, ("ZOOM IN", 90, 64, 48)),
    (144, 66, 62, 12, 0, 15, ("ZOOM OUT", 146, 64, 58)),
    (48, 82, 124, 13, 0, 15, ("SELECT UP/DOWN", 50, 80, 120)),
    (0, 98, 228, 14, 0, 15, ("MENU MODE CONTROLS VIEWER", 2, 96, 222)),
]

# (u, v, width, height, text, prefer_pil) from mes_scan.spr3d unique rects.
MES_SCAN_RECTS: list[tuple[int, int, int, int, str, bool]] = [
    (0, 0, 64, 16, "SCAN", False),
    (64, 0, 32, 16, "NOW!", False),
    (96, 0, 40, 16, "MODE", False),
    (160, 0, 96, 16, "COMPLETE FORM", False),
    (0, 16, 56, 16, "FRONT", False),
    (56, 16, 48, 16, "REAR", False),
    (104, 16, 64, 16, "KAMEN RIDER", False),
    (168, 16, 64, 16, "DECADE", False),
    (0, 32, 72, 16, "USE KAMEN RIDE", False),
    (80, 32, 32, 16, "NOW!", False),
    (112, 32, 128, 16, "KAMEN RIDER W'S", False),
    (112, 32, 112, 16, "KAMEN RIDER W", False),
    (0, 48, 88, 16, "HERO CARD", False),
    (88, 48, 104, 16, "SPECIAL CARD", False),
    (192, 48, 56, 16, "MORE", False),
    (0, 64, 16, 16, "", False),
    (16, 64, 56, 16, "SCAN", False),
    (72, 64, 72, 16, "IT NOW!!", False),
    (144, 64, 56, 16, "NOW?", False),
    (200, 64, 40, 16, "NOW", False),
    (240, 64, 16, 16, "AS", False),
    (64, 80, 72, 16, "CARD!", False),
    (136, 80, 120, 16, "COMPLETE SCAN", False),
    (64, 96, 56, 16, "CARD", False),
    (120, 96, 32, 16, "", False),
    (192, 96, 32, 16, "THIS", False),
    (224, 96, 16, 16, "IS", False),
    (0, 112, 80, 16, "THIS CARD IS", False),
    (80, 112, 72, 16, "MISMATCH!", False),
    (152, 112, 88, 16, "MEMORY CHANGE", False),
    (0, 128, 144, 16, "ALREADY SCANNED!", False),
    (144, 128, 72, 16, "DENIED!", False),
    (0, 144, 88, 16, "DONE!", False),
    (88, 144, 120, 16, "CAN'T USE NOW!", False),
    (0, 160, 192, 16, "SET TO COMPLETE FORM", False),
    (192, 160, 64, 24, "SCAN", True),
    (0, 176, 128, 16, "USE THIS CARD?", False),
    (128, 176, 64, 16, "FIGHT!", False),
    (200, 184, 56, 24, "COMPLETE", True),
    (0, 192, 80, 16, "BINDER", False),
    (80, 192, 120, 16, "NEEDS MORE CARDS!", False),
    (0, 208, 72, 16, "IF YOU SKIP", False),
    (72, 208, 24, 16, "W", False),
    (224, 208, 32, 24, "!", True),
    (0, 224, 120, 16, "CARD NOT SCANNED", False),
    (120, 224, 76, 16, "AUTO CARD", False),
    (0, 240, 112, 16, "W CYCLONE JOKER", False),
    (112, 240, 88, 16, "FIGHT!", False),
    # Unreferenced text leftovers still present in the atlas sheet.
    (208, 144, 48, 16, "DECADE", False),
    (96, 208, 104, 16, "W CYCLONE JOKER", False),
]


# (u, v, width, height, text) from mmenu_under0.spr3d text rects (bg 0).
MMENU_UNDER0_RECTS: list[tuple[int, int, int, int, str]] = [
    (48, 256, 36, 16, "OLD"),
    (0, 272, 52, 16, "THE CARD"),
    (88, 272, 40, 16, "UP"),
    (0, 288, 40, 16, "DATA"),
    (40, 288, 56, 16, "SELECT"),
    (96, 288, 80, 16, "NEW GAME"),
    (176, 288, 56, 16, "START"),
    (0, 304, 32, 16, "YES"),
    (32, 304, 48, 16, "NO"),
    (112, 304, 96, 16, "MAIN MENU"),
    (208, 304, 40, 16, "CARD"),
    (56, 320, 72, 16, "BOY"),
    (128, 320, 72, 16, "GIRL"),
    (200, 320, 56, 16, "TRADE"),
    (0, 336, 72, 16, "STORY"),
    (72, 336, 72, 16, "BINDER"),
    (144, 336, 80, 16, "FREERIDE"),
    (0, 352, 72, 16, "PASSWORD"),
    (72, 352, 48, 16, "1P"),
    (120, 352, 48, 16, "2P"),
    (168, 352, 48, 16, "BATTLE"),
    (216, 352, 16, 16, ""),
    (0, 368, 56, 16, "RIVAL"),
    (56, 368, 32, 16, "WAIT"),
    (88, 368, 48, 16, "FIND"),
    (136, 368, 56, 16, "COMM"),
    (192, 368, 44, 16, "ROOM"),
    (240, 368, 15, 16, ""),
    (0, 384, 40, 16, "SEND"),
    (40, 384, 72, 16, "EDIT"),
    (112, 384, 56, 16, "CREATE"),
    (176, 400, 40, 16, "MODE"),
    (216, 400, 16, 16, ""),
    (0, 416, 128, 16, "TODAY'S ALLOWANCE"),
    (0, 432, 128, 16, "OPPONENT FOUND"),
    (128, 432, 96, 16, "PLEASE CHOOSE"),
    (0, 448, 80, 16, "COMM RIVAL"),
    (80, 448, 16, 16, ""),
    (96, 448, 80, 16, "SEARCHING"),
    (176, 448, 72, 16, "WAITING"),
    (0, 464, 48, 16, "CHOOSE!"),
    (48, 464, 48, 16, "CONNECT"),
    (96, 464, 96, 16, "FAILED"),
    (0, 480, 72, 16, "TAKE OVER"),
    (72, 480, 104, 16, "WHERE TO SAVE"),
    (176, 480, 72, 16, "PLAYER"),
    (0, 496, 96, 16, "USE THIS DATA"),
    (96, 496, 88, 16, "DATA EXISTS!"),
    (192, 496, 40, 16, "NAME"),
    (232, 496, 16, 16, ""),
    # Text in the atlas sheet not referenced by mmenu_under0.spr3d.
    (80, 304, 32, 16, "ERASE"),
    (0, 320, 56, 16, "CREATE"),
    (168, 384, 80, 16, "PLAYER"),
    (0, 400, 48, 16, "NAME"),
    (48, 400, 77, 16, "INPUT"),
    (128, 400, 44, 16, "SAVE"),
    (128, 416, 118, 16, "GP INCREASED!"),
    (192, 464, 56, 16, "COMPLETE"),
]


# Text rects from spotname01.spr3d; overlapping quads are resolved in the spr3d.
SPOTNAME01_RECTS: list[tuple[int, int, int, int, str]] = [
    (212, 24, 44, 12, "STAMINA"),
    (212, 36, 44, 12, "ATTACK"),
    (212, 48, 44, 12, "DEFENSE"),
    (212, 60, 44, 12, "FINISHER"),
    (144, 36, 36, 12, "ACTION"),
    (204, 72, 40, 8, "ACCEL FORM"),
    (120, 80, 52, 12, "SUBSTATION"),
    (172, 80, 36, 12, "JUNGLE"),
    (208, 80, 48, 12, "FLOODWAY"),
    (120, 92, 36, 12, "PARK"),
    (156, 92, 44, 12, "MIGHTY"),
    (200, 92, 20, 12, "STN"),
    (220, 92, 24, 12, "ALLEY"),
    (0, 104, 35, 12, "TOURNEY"),
    (60, 104, 68, 12, "SHOPPING"),
    (128, 104, 28, 12, "GAME"),
    (156, 104, 32, 12, "CENTER"),
    (220, 104, 28, 12, "TV"),
    (0, 116, 56, 12, "DELUSION"),
    (56, 116, 52, 12, "SHOPPING"),
    (108, 116, 32, 12, "CORNER"),
    (180, 116, 36, 12, "OFFICE"),
    (216, 116, 36, 12, "PENGUIN"),
    (216, 164, 40, 12, "POWER"),
    (220, 176, 24, 12, "STN"),
    (156, 176, 64, 12, "BIG AREA"),
    (140, 192, 36, 12, "ATTACK"),
]

SPOTNAME01_CLEAR_RECTS: list[tuple[int, int, int, int]] = [
    (36, 104, 24, 12),
]

# Name-entry keyboard command row in key.char / key_blank.char (x, y, w, h, text).
KEYBOARD_COMMANDS: list[tuple[int, int, int, int, str]] = [
    (0, 192, 40, 16, "SMALL"),
    (53, 192, 54, 16, "CONFIRM"),
    (112, 192, 40, 16, "BACK"),
    (154, 192, 44, 16, "NEXT"),
]


# Word rects from story_map0.spr3d (white text on the dark map background).
STORY_MAP0_RECTS: list[tuple[int, int, int, int, str]] = [
    (80, 92, 32, 12, "KONDO"),
    (112, 92, 76, 12, "MAIKAI OFFICE"),
    (16, 104, 24, 12, "SOGO"),
    (40, 104, 28, 12, "MARINE"),
    (68, 104, 44, 12, "OMOTE"),
    (112, 104, 32, 12, "SCHOOL"),
    (144, 104, 32, 12, "INN"),
    (176, 104, 40, 12, "JUNK"),
    (16, 116, 48, 12, "FLOODWAY"),
    (84, 116, 20, 12, "UP"),
    (104, 116, 20, 12, "LOW"),
    (124, 116, 20, 12, "RGT"),
    (144, 116, 28, 12, "LEFT"),
    (172, 116, 56, 12, "ITEM STORE"),
    (16, 128, 24, 12, "STN"),
    (72, 128, 76, 12, "SHOPPING CENTER"),
    (148, 128, 56, 12, "DELUSION"),
    (204, 128, 28, 12, "AREA"),
    (16, 140, 40, 12, "CENTER"),
    (92, 140, 36, 12, "PENGUIN"),
    (128, 140, 40, 12, "POWER"),
    (168, 140, 64, 12, "BIG AREA"),
    (56, 140, 35, 12, "OFFICE"),
    (204, 92, 30, 12, "SHOP"),
    (16, 152, 60, 12, "LAB"),
    (76, 152, 68, 12, "SHOPPING"),
    (144, 152, 28, 12, "GAME"),
    (172, 152, 32, 12, "CENTER"),
    (204, 152, 28, 12, "TV"),
    (16, 164, 52, 12, "POWER SUB"),
    (68, 164, 36, 12, "JUNGLE"),
    (104, 164, 36, 12, "PARK"),
    (140, 164, 64, 12, "MIGHTY STN"),
    (204, 164, 24, 12, "ALLEY"),
    (0, 192, 84, 12, "SAIKYO CITY"),
    (84, 192, 60, 12, "OFFICE AREA"),
    (144, 192, 72, 12, "MIDOURIN"),
    (0, 204, 52, 12, "MAIN ST"),
    (52, 204, 44, 12, "SUBURBS"),
    (96, 204, 44, 12, "4TH FL"),
    (140, 204, 44, 12, "HARBOR"),
]

# White-box labels with black text (background index 15, text index 1).
STORY_MAP0_DARK_RECTS: list[tuple[int, int, int, int, str]] = [
    (184, 208, 28, 8, "ENJOY"),
    (104, 216, 80, 8, "DASH MODE SET"),
    (184, 216, 44, 8, "COMPLETE"),
]



# (x, y, width, height, bg, color, (text, tx, ty, max_width, max_height, prefer_pil))
CF_SCANUP01_LINES: list[
    tuple[int, int, int, int, int, int, tuple[str, int, int, int, int, bool]]
] = [
    (0, 20, 55, 11, 0, 15, ("Stamina", 2, 18, 50, 14, False)),
    (0, 36, 45, 11, 0, 15, ("Attack", 2, 34, 42, 14, False)),
    (0, 52, 45, 11, 0, 15, ("Defense", 2, 50, 42, 14, False)),
    (0, 68, 45, 11, 0, 15, ("Finisher", 2, 66, 42, 14, False)),
    (50, 35, 30, 13, 0, 15, ("Minus", 52, 33, 28, 14, False)),
    (3, 114, 25, 13, 0, 15, ("pcs", 5, 112, 21, 14, False)),
    (35, 114, 25, 13, 0, 15, ("left", 37, 112, 21, 14, False)),
    (70, 113, 35, 13, 0, 15, ("sec", 72, 111, 31, 14, False)),
    (0, 131, 184, 18, 0, 15, ("Complete Scan Mode", 2, 131, 180, 18, True)),
]


def _nitro_ink_width(font, text: str) -> int:
    pen = 0
    min_x = None
    max_x = 0
    for char in text:
        glyph = font.glyph(char)
        if glyph is not None:
            for row in glyph:
                for gx, value in enumerate(row):
                    if value:
                        left = pen + gx
                        if min_x is None or left < min_x:
                            min_x = left
                        if left + 1 > max_x:
                            max_x = left + 1
        pen += font.advance(char)
    if min_x is None:
        return 0
    return max_x - min_x


def _stamp_fitted(
    pixels: bytearray,
    texture,
    font,
    text: str,
    x: int,
    y: int,
    max_width: int,
    color_index: int,
    *,
    max_height: int = 14,
    prefer_pil: bool = False,
) -> int:
    """Draw mixed-case text with NFTR when it fits, else with a scaled PIL font."""
    ink_width = _nitro_ink_width(font, text)
    if not prefer_pil and ink_width <= max_width:
        pen = x
        min_x = None
        for char in text:
            glyph = font.glyph(char)
            advance = font.advance(char)
            if glyph is not None:
                for gy, row in enumerate(glyph):
                    for gx, value in enumerate(row):
                        if not value:
                            continue
                        if min_x is None or gx < min_x:
                            min_x = gx
                        set_index(pixels, texture, pen + gx, y + gy, color_index)
            pen += advance
        return pen - x

    from PIL import Image, ImageDraw, ImageFont

    chosen = None
    for size in range(max_height + 2, 5, -1):
        pil_font = ImageFont.load_default(size=size)
        bbox = pil_font.getbbox(text)
        width = bbox[2] - bbox[0]
        height = bbox[3] - bbox[1]
        if width <= max_width and height <= max_height:
            chosen = (pil_font, bbox, width, height)
            break
    if chosen is None:
        pil_font = ImageFont.load_default(size=6)
        bbox = pil_font.getbbox(text)
        chosen = (pil_font, bbox, bbox[2] - bbox[0], bbox[3] - bbox[1])
    pil_font, bbox, width, height = chosen
    canvas = Image.new("L", (max(1, width + 2), max(1, height + 2)), 0)
    ImageDraw.Draw(canvas).text((1 - bbox[0], 1 - bbox[1]), text, font=pil_font, fill=255)
    offset_y = y + max(0, (max_height - height) // 2) - 1
    for py in range(canvas.height):
        for px in range(canvas.width):
            if canvas.getpixel((px, py)) >= 96:
                set_index(pixels, texture, x + px - 1, offset_y + py, color_index)
    return width


def _render_text_strip(
    text: str,
    width: int,
    max_width: int,
    height: int,
    *,
    size: int | None = None,
) -> list[list[int]]:
    from PIL import Image, ImageDraw, ImageFont

    if size is None:
        chosen = None
        for candidate in range(height + 2, 5, -1):
            pil_font = ImageFont.load_default(size=candidate)
            bbox = pil_font.getbbox(text)
            if bbox[2] - bbox[0] <= max_width and bbox[3] - bbox[1] <= height:
                chosen = candidate
                break
        size = chosen if chosen is not None else 6
    pil_font = ImageFont.load_default(size=size)
    bbox = pil_font.getbbox(text)
    text_width = max(1, bbox[2] - bbox[0])
    text_height = max(1, bbox[3] - bbox[1])
    canvas = Image.new("L", (text_width + 2, text_height + 2), 0)
    ImageDraw.Draw(canvas).text((1 - bbox[0], 1 - bbox[1]), text, font=pil_font, fill=255)
    strip = [[0] * width for _ in range(height)]
    offset_y = max(0, (height - text_height) // 2) - 1
    for py in range(canvas.height):
        for px in range(canvas.width):
            if canvas.getpixel((px, py)) < 96:
                continue
            tx = px - 1
            ty = offset_y + py
            if 0 <= tx < width and 0 <= ty < height:
                strip[ty][tx] = 15
    return strip


def _blit_strip(
    pixels: bytearray,
    texture,
    strip: list[list[int]],
    dst_x: int,
    dst_y: int,
    src_x: int,
    src_y: int,
    width: int,
    height: int,
) -> None:
    strip_height = len(strip)
    strip_width = len(strip[0]) if strip_height else 0
    for yy in range(height):
        sy = src_y + yy
        if not 0 <= sy < strip_height:
            continue
        for xx in range(width):
            sx = src_x + xx
            if 0 <= sx < strip_width and strip[sy][sx]:
                set_index(pixels, texture, dst_x + xx, dst_y + yy, strip[sy][sx])


def _draw_antialias_text(
    pixels: bytearray,
    texture,
    text: str,
    x: int,
    y: int,
    width: int,
    height: int,
    size: int = 12,
) -> None:
    from PIL import Image, ImageDraw, ImageFont

    pil_font = ImageFont.load_default(size=size)
    bbox = pil_font.getbbox(text)
    text_width = max(1, bbox[2] - bbox[0])
    text_height = max(1, bbox[3] - bbox[1])
    canvas = Image.new("L", (text_width + 2, text_height + 2), 0)
    ImageDraw.Draw(canvas).text((1 - bbox[0], 1 - bbox[1]), text, font=pil_font, fill=255)
    levels = (0, 90, 123, 148, 180, 205, 230, 255)
    offset_x = x + max(0, (width - text_width) // 2)
    offset_y = y + max(0, (height - text_height) // 2)
    for py in range(canvas.height):
        for px in range(canvas.width):
            value = canvas.getpixel((px, py))
            if not value:
                continue
            index = min(range(8), key=lambda i: abs(levels[i] - value))
            if index:
                set_index(pixels, texture, offset_x + px - 1, offset_y + py, index)


def _edit_4bpp_texture(data: bytes, width: int, draw) -> bytes:
    texture = parse_4bpp(data, width=width)
    pixels = bytearray(texture.pixels)
    draw(texture, pixels)
    return replace_pixels(data, bytes(pixels), image=texture)


def edit_button3d(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        for y, clear_width, bg, color, chunks in BUTTON3D_LINES:
            fill_rect(pixels, texture, 0, y, clear_width, 16, bg)
            for text, x, max_width in chunks:
                _stamp_fitted(pixels, texture, font, text, x, y - 1, max_width, color)

    return _edit_4bpp_texture(data, 256, draw)


def edit_err_connect(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        for x, y, width, height, bg, color, (tx, ty), text in (
            ERR_CONNECT_TOP_BOX,
            ERR_CONNECT_BOTTOM_BOX,
        ):
            fill_rect(pixels, texture, x, y, width, height, bg)
            _stamp_fitted(pixels, texture, font, text, tx, ty, width - tx - 4, color)

    return _edit_4bpp_texture(data, 256, draw)


def edit_menu_card2(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        for x, y, width, height, bg, color, (text, tx, max_width) in MENU_CARD2_LINES:
            fill_rect(pixels, texture, x, y, width, height, bg)
            _stamp_fitted(pixels, texture, font, text, tx, y - 1, max_width, color)

    return _edit_4bpp_texture(data, 256, draw)


def edit_select3d(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        for x, y, width, height, bg, color, (text, tx, max_width) in SELECT3D_LINES:
            fill_rect(pixels, texture, x, y, width, height, bg)
            _stamp_fitted(pixels, texture, font, text, tx, y, max_width, color)

    return _edit_4bpp_texture(data, 256, draw)


def edit_cf_scanup01(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        for x, y, width, height, bg, color, spec in CF_SCANUP01_LINES:
            text, tx, ty, max_width, max_height, prefer_pil = spec
            fill_rect(pixels, texture, x, y, width, height, bg)
            _stamp_fitted(
                pixels,
                texture,
                font,
                text,
                tx,
                ty,
                max_width,
                color,
                max_height=max_height,
                prefer_pil=prefer_pil,
            )

    return _edit_4bpp_texture(data, 256, draw)


def edit_photo_up_char(data: bytes, font) -> bytes:
    texture = parse(data)
    pixels = bytearray(texture.pixels)
    for x, y, width, height, bg, color, (text, tx, ty, max_width) in PHOTO_UP_LINES:
        fill_rect(pixels, texture, x, y, width, height, bg)
        _stamp_fitted(pixels, texture, font, text, tx, ty, max_width, color)
    return replace_pixels(data, bytes(pixels), image=texture)


def edit_mes_scan(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        for u, v, width, height, text, prefer_pil in MES_SCAN_RECTS:
            fill_rect(pixels, texture, u, v, width, height, 0)
            if not text:
                continue
            if prefer_pil:
                _stamp_fitted(
                    pixels,
                    texture,
                    font,
                    text,
                    u,
                    v,
                    width,
                    15,
                    max_height=max(8, height - 2),
                    prefer_pil=True,
                )
            else:
                _stamp_fitted(pixels, texture, font, text, u, v - 1, width, 15)

    return _edit_4bpp_texture(data, 256, draw)


def edit_mmenu_under0(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        # "Ⓑ もどる" button: keep the B icon and its pill border (bg index 1).
        fill_rect(pixels, texture, 109, 211, 39, 18, 1)
        _stamp_fitted(pixels, texture, font, "BACK", 110, 210, 37, 15)
        for u, v, width, height, text in MMENU_UNDER0_RECTS:
            fill_rect(pixels, texture, u, v, width, height, 0)
            if not text:
                continue
            _stamp_fitted(pixels, texture, font, text, u, v - 1, width, 15)

    return _edit_4bpp_texture(data, 256, draw)


def edit_spotname01(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        for u, v, width, height, text in SPOTNAME01_RECTS:
            fill_rect(pixels, texture, u, v, width, height, 0)
            _stamp_fitted(
                pixels,
                texture,
                font,
                text,
                u,
                v,
                width,
                15,
                max_height=height,
                prefer_pil=True,
            )
        for u, v, width, height in SPOTNAME01_CLEAR_RECTS:
            fill_rect(pixels, texture, u, v, width, height, 0)

        for u, v, width, height, text in (
            (32, 217, 35, 9, "SCHOOL"),
            (32, 236, 43, 9, "TOY"),
        ):
            fill_rect(pixels, texture, u, v, width, height, 0)
            _stamp_fitted(
                pixels,
                texture,
                font,
                text,
                u,
                v,
                width,
                15,
                max_height=height,
                prefer_pil=True,
            )

        def paste_rect(u, v, width, height, strip, src_x=0, src_y=0):
            fill_rect(pixels, texture, u, v, width, height, 0)
            _blit_strip(pixels, texture, strip, u, v, src_x, src_y, width, height)

        # rec28: グラウンド -> GROUND, split across three atlas pieces.
        ground = _render_text_strip("GROUND", 44, 44, 9)
        paste_rect(32, 208, 20, 9, ground, 0, 0)
        paste_rect(52, 208, 16, 9, ground, 28, 0)
        paste_rect(68, 217, 10, 9, ground, 19, 0)

        # rec32: ショップ -> SHOP, split across two pieces (second piece is 1px lower).
        shop = _render_text_strip("SHOP", 30, 30, 9)
        paste_rect(192, 48, 20, 9, shop, 0, 0)
        paste_rect(192, 57, 10, 8, shop, 20, 1)

        # rec33: アミューズメント + パーク -> AMUSEMENT PARK; the PARK suffix is
        # shared with rec30 (マリンパーク -> SEA PARK).
        amusement = _render_text_strip("AMUSEMENT", 56, 55, 10, size=8)
        park = _render_text_strip(" PARK", 24, 24, 10, size=8)
        sea = _render_text_strip("SEA", 24, 24, 10, size=8)
        paste_rect(32, 245, 48, 10, amusement, 0, 0)
        fill_rect(pixels, texture, 68, 208, 12, 9, 0)
        _blit_strip(pixels, texture, amusement, 68, 208, 47, 1, 8, 9)
        paste_rect(56, 226, 24, 10, park, 0, 0)
        paste_rect(32, 226, 24, 10, sea, 0, 0)

    return _edit_4bpp_texture(data, 256, draw)


def edit_keyboard_char(data: bytes) -> bytes:
    texture = parse(data)
    pixels = bytearray(texture.pixels)
    for x, y, width, height, text in KEYBOARD_COMMANDS:
        fill_rect(pixels, texture, x, y, width, height, 0)
        _draw_antialias_text(pixels, texture, text, x, y, width, height, size=12)
    return replace_pixels(data, bytes(pixels), image=texture)


def edit_spotname01_spr3d(data: bytes) -> bytes:
    import struct

    buffer = bytearray(data)
    count = struct.unpack_from("<I", buffer, 12)[0]
    table_offset = struct.unpack_from("<I", buffer, 16)[0]
    offsets = struct.unpack_from(f"<{count}I", buffer, table_offset)
    for record_index, record in enumerate(offsets):
        quad_count, quad_offset = struct.unpack_from("<II", buffer, record)
        for index in range(quad_count):
            start = quad_offset + index * 20
            flags_a, flags_b, x, y, w, h, u, v, tw, th = struct.unpack_from(
                "<HHhhhhHHHH", buffer, start
            )
            rect = (u, v, abs(w), abs(h))
            if record_index == 26 and rect == (156, 80, 16, 12):
                # 発電所: reuse the translated STN rect instead of the suffix that
                # overlaps the full 変電所 word.
                struct.pack_into("<hh", buffer, start + 4, -78, y)
                struct.pack_into("<hh", buffer, start + 8, 20, 12)
                struct.pack_into("<HHHH", buffer, start + 12, 200, 92, 20, 12)
            elif record_index == 24 and rect == (180, 116, 20, 12):
                # 大会事務局: use the full 36px OFFICE rect.
                struct.pack_into("<hh", buffer, start + 4, -83, y)
                struct.pack_into("<hh", buffer, start + 8, 36, 12)
                struct.pack_into("<HHHH", buffer, start + 12, 180, 116, 36, 12)
            elif record_index == 24 and rect == (36, 104, 24, 12):
                # Clear suffix quad moved after OFFICE so it no longer overlaps it.
                struct.pack_into("<hh", buffer, start + 4, -47, y)
            elif record_index == 23 and rect == (200, 92, 20, 12):
                # Add a small gap between MIGHTY and STN.
                struct.pack_into("<h", buffer, start + 4, -74)
    return bytes(buffer)


def edit_story_map0(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        for u, v, width, height, text in STORY_MAP0_RECTS:
            fill_rect(pixels, texture, u, v, width, height, 0)
            _stamp_fitted(
                pixels,
                texture,
                font,
                text,
                u,
                v,
                width,
                15,
                max_height=height,
                prefer_pil=True,
            )
        for u, v, width, height, text in STORY_MAP0_DARK_RECTS:
            fill_rect(pixels, texture, u, v, width, height, 15)
            _stamp_fitted(
                pixels,
                texture,
                font,
                text,
                u,
                v,
                width,
                1,
                max_height=height,
                prefer_pil=True,
            )

    return _edit_4bpp_texture(data, 256, draw)


def edit_story_map0_spr3d(data: bytes) -> bytes:
    import struct

    buffer = bytearray(data)
    count = struct.unpack_from("<I", buffer, 12)[0]
    table_offset = struct.unpack_from("<I", buffer, 16)[0]
    offsets = struct.unpack_from(f"<{count}I", buffer, table_offset)
    for record in offsets:
        quad_count, quad_offset = struct.unpack_from("<II", buffer, record)
        for index in range(quad_count):
            start = quad_offset + index * 20
            fields = struct.unpack_from("<HHhhhhHHHH", buffer, start)
            flags_a, flags_b, x, y, w, h, u, v, tw, th = fields
            if (u, v, abs(w), abs(h)) != (76, 140, 15, 12):
                continue
            # Relocate the overlapping 'ショ' suffix to the free atlas area and
            # widen it to 30px for the English 'SHOP' label.
            struct.pack_into("<hh", buffer, start + 4, 55, 68)
            struct.pack_into("<hh", buffer, start + 8, 30, 12)
            struct.pack_into("<HHHH", buffer, start + 12, 204, 92, 30, 12)
    return bytes(buffer)


def edit_ver_title_char(data: bytes, version: int) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    texture = parse(data)
    width, height = texture.width, texture.height
    original = Image.new("RGB", (width, height))
    source = original.load()
    for y in range(height):
        for x in range(width):
            source[x, y] = texture.palette[texture.index_at(x, y)]
    image = original.copy()
    draw = ImageDraw.Draw(image)
    x0, y0, x1, y1 = 34, 42, 242, 164
    draw.rounded_rectangle((x0, y0, x1, y1), radius=9, fill=(10, 16, 28), outline=(255, 200, 40), width=3)
    draw.rounded_rectangle(
        (x0 + 4, y0 + 4, x1 - 4, y1 - 4), radius=6, outline=(255, 232, 140), width=1
    )

    def fitted(text: str, max_width: int, max_height: int, start: int):
        for size in range(start, 6, -1):
            face = ImageFont.load_default(size=size)
            left, top, right, bottom = face.getbbox(text)
            if right - left <= max_width and bottom - top <= max_height:
                return face, (left, top, right, bottom)
        face = ImageFont.load_default(size=6)
        return face, face.getbbox(text)

    def centered(text: str, center_y: int, max_width: int, max_height: int, start: int, fill, stroke=None):
        face, box = fitted(text, max_width, max_height, start)
        tw = box[2] - box[0]
        th = box[3] - box[1]
        tx = (width - tw) // 2 - box[0]
        ty = center_y - th // 2 - box[1]
        if stroke is None:
            draw.text((tx, ty), text, font=face, fill=fill)
        else:
            stroke_fill, stroke_width = stroke
            draw.text(
                (tx, ty),
                text,
                font=face,
                fill=fill,
                stroke_width=stroke_width,
                stroke_fill=stroke_fill,
            )

    centered("KAMEN RIDER BATTLE", 58, 186, 16, 20, (255, 214, 64))
    centered("GANBARIDE", 98, 190, 46, 48, (255, 255, 255), ((214, 48, 20), 2))
    centered("CARD BATTLE WAR", 138, 170, 12, 16, (255, 255, 255))
    centered(f"VER. {version}", 152, 90, 10, 14, (255, 214, 64))

    palette = texture.palette
    cache: dict[tuple[int, int, int], int] = {}

    def nearest(rgb: tuple[int, int, int]) -> int:
        cached = cache.get(rgb)
        if cached is not None:
            return cached
        best_index = 0
        best_distance = None
        for index, color in enumerate(palette):
            distance = (
                (rgb[0] - color[0]) ** 2
                + (rgb[1] - color[1]) ** 2
                + (rgb[2] - color[2]) ** 2
            )
            if best_distance is None or distance < best_distance:
                best_distance = distance
                best_index = index
        cache[rgb] = best_index
        return best_index

    pixels = bytearray(texture.pixels)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            old = original.getpixel((x, y))
            new = image.getpixel((x, y))
            if new != old:
                position = y * width + x
                pixels[position] = nearest(new)
    return replace_pixels(data, bytes(pixels), image=texture)


def edit_freeride_cardget_bg(data: bytes) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    texture = parse(data)
    width, height = texture.width, texture.height
    original = Image.new("RGB", (width, height))
    source = original.load()
    for y in range(height):
        for x in range(width):
            source[x, y] = texture.palette[texture.index_at(x, y)]
    image = original.copy()
    draw = ImageDraw.Draw(image)
    face = None
    box = None
    for size in range(30, 7, -1):
        candidate = ImageFont.load_default(size=size)
        bounds = candidate.getbbox("CARD LOTTERY")
        if bounds[2] - bounds[0] <= 170 and bounds[3] - bounds[1] <= 20:
            face, box = candidate, bounds
            break
    if face is None or box is None:
        face = ImageFont.load_default(size=12)
        box = face.getbbox("CARD LOTTERY")
    tw = box[2] - box[0]
    th = box[3] - box[1]
    for half in (0, 256):
        draw.rounded_rectangle(
            (half + 34, 0, half + 232, 31),
            radius=14,
            fill=(14, 20, 34),
            outline=(255, 205, 60),
            width=3,
        )
        draw.rounded_rectangle(
            (half + 38, 3, half + 228, 29),
            radius=11,
            outline=(255, 232, 150),
            width=1,
        )
        tx = half + (256 - tw) // 2 - box[0]
        ty = (32 - th) // 2 - box[1]
        draw.text(
            (tx, ty),
            "CARD LOTTERY",
            font=face,
            fill=(255, 245, 200),
            stroke_width=1,
            stroke_fill=(90, 40, 10),
        )
    palette = texture.palette
    cache: dict[tuple[int, int, int], int] = {}

    def nearest(rgb: tuple[int, int, int]) -> int:
        cached = cache.get(rgb)
        if cached is not None:
            return cached
        best_index = 0
        best_distance = None
        for index, color in enumerate(palette):
            distance = (
                (rgb[0] - color[0]) ** 2
                + (rgb[1] - color[1]) ** 2
                + (rgb[2] - color[2]) ** 2
            )
            if best_distance is None or distance < best_distance:
                best_distance = distance
                best_index = index
        cache[rgb] = best_index
        return best_index

    pixels = bytearray(texture.pixels)
    for half in (0, 256):
        for y in range(0, 32):
            for x in range(34, 233):
                old = original.getpixel((half + x, y))
                new = image.getpixel((half + x, y))
                if new != old:
                    position = y * width + half + x
                    pixels[position] = nearest(new)
    return replace_pixels(data, bytes(pixels), image=texture)


def _dominant_bright_index(texture, x: int, y: int, width: int, height: int) -> int:
    counts: dict[int, int] = {}
    for yy in range(y, y + height):
        for xx in range(x, x + width):
            index = texture.index_at(xx, yy)
            if index < len(texture.palette):
                r, g, b = texture.palette[index]
                if 0.299 * r + 0.587 * g + 0.114 * b > 60:
                    counts[index] = counts.get(index, 0) + 1
    if not counts:
        return 15
    return max(counts, key=counts.__getitem__)


def _nitro_ink_width(nitro, text: str) -> int:
    pen = 0
    right = 0
    for char in text:
        glyph = nitro.glyph(char)
        if glyph is not None:
            for gy, row in enumerate(glyph):
                for gx, value in enumerate(row):
                    if value:
                        right = max(right, pen + gx + 1)
        pen += nitro.advance(char)
    return right


def _stamp_small_label(
    pixels: bytearray,
    texture,
    nitro,
    text: str,
    x: int,
    y: int,
    width: int,
    height: int,
    color_index: int,
) -> None:
    ink_width = _nitro_ink_width(nitro, text)
    start_x = x + (1 if ink_width + 2 <= width else 0)
    stamp_y = y - 2

    def put(px: int, py: int, index: int) -> None:
        if x <= px < x + width and y <= py < y + height:
            set_index(pixels, texture, px, py, index)

    pen = start_x
    for char in text:
        glyph = nitro.glyph(char)
        advance = nitro.advance(char)
        if glyph is not None:
            for gy in range(nitro.cell_height):
                row = glyph[gy]
                for gx in range(nitro.cell_width):
                    if not row[gx]:
                        continue
                    put(pen + gx + 1, stamp_y + gy + 1, 1)
            for gy in range(nitro.cell_height):
                row = glyph[gy]
                for gx in range(nitro.cell_width):
                    if row[gx]:
                        put(pen + gx, stamp_y + gy, color_index)
        pen += advance


def _stamp_sliced_label(pixels: bytearray, texture, font, rects, text: str) -> None:
    from .textfmt import to_fullwidth

    total_width = sum(width for _x, _y, width, _height in rects)
    canvas = [[False] * total_width for _ in range(16)]
    pen = max(0, (total_width - 8 * len(text)) // 2)
    for char in to_fullwidth(text):
        glyph = font.glyph(char)
        if glyph is not None:
            for gy in range(16):
                for gx in range(8):
                    if glyph[gy][gx] and pen + gx < total_width:
                        canvas[gy][pen + gx] = True
        pen += 8
    offset = 0
    for x, y, width, height in rects:
        fill_rect(pixels, texture, x, y, width, height, 0)
        for yy in range(min(height, 16)):
            for xx in range(width):
                if offset + xx < total_width and canvas[yy][offset + xx]:
                    set_index(pixels, texture, x + xx, y + yy, 15)
        offset += width


def edit_menu_card(data: bytes, font, nitro) -> bytes:
    texture = parse(data)
    pixels = bytearray(texture.pixels)
    for x, y, width, height, text in MENU_CARD_LABELS:
        fill_rect(pixels, texture, x, y, width, height, 0)
        offset = 1 if 8 * len(text) + 1 <= width else 0
        stamp_text(pixels, texture, font, text, x + offset, y, 15)
    for x, y, width, height, text in MENU_CARD_SMALL_LABELS:
        color = _dominant_bright_index(texture, x, y, width, height)
        fill_rect(pixels, texture, x, y, width, height, 0)
        _stamp_small_label(pixels, texture, nitro, text, x, y, width, height, color)
    for x, y, width, height in MENU_CARD_CLEAR_RECTS:
        fill_rect(pixels, texture, x, y, width, height, 0)
    rects, text = MENU_CARD_SLICED_HEADER
    _stamp_sliced_label(pixels, texture, font, rects, text)
    return replace_pixels(data, bytes(pixels))


def _nitro_ink_bbox(nitro, text: str) -> tuple[int, int]:
    pen = 0
    left = None
    right = 0
    for char in text:
        glyph = nitro.glyph(char)
        if glyph is not None:
            for row in glyph:
                for gx, value in enumerate(row):
                    if value:
                        if left is None:
                            left = pen + gx
                        right = max(right, pen + gx + 1)
        pen += nitro.advance(char)
    if left is None:
        return 0, 0
    return left, right


def edit_mes_trade(data: bytes, nitro) -> bytes:
    texture = parse(data)
    pixels = bytearray(texture.pixels)
    for y in range(0, 32, 16):
        fill_rect(pixels, texture, 128, y, 128, 16, 0)
    for y in range(32, 128, 16):
        fill_rect(pixels, texture, 0, y, 256, 16, 0)
    for (x, y), text in MES_TRADE_TEXTS:
        nitro.stamp(pixels, texture, text, x, y, 15)
    for right, y, text in MES_TRADE_RIGHT_TEXTS:
        left, right_edge = _nitro_ink_bbox(nitro, text)
        start = right - (right_edge - left) - left
        nitro.stamp(pixels, texture, text, start, y, 15)
    return replace_pixels(data, bytes(pixels))


def edit_mes_trade_spr3d(data: bytes, texture_data: bytes) -> bytes:
    import struct

    texture = parse(texture_data)
    ink: dict[tuple[int, int, int, int], tuple[int, int]] = {}
    for record in MES_TRADE_LAYOUT.values():
        for rect, _gap in record:
            if rect in ink:
                continue
            x, y, width, height = rect
            left = None
            right = None
            for xx in range(x, x + width):
                if any(texture.index_at(xx, yy) != 0 for yy in range(y, y + height)):
                    if left is None:
                        left = xx
                    right = xx
            if left is None or right is None:
                ink[rect] = (0, 0)
            else:
                ink[rect] = (left - x, right - x + 1)

    buffer = bytearray(data)
    count = struct.unpack_from("<I", buffer, 12)[0]
    table_offset = struct.unpack_from("<I", buffer, 16)[0]
    offsets = struct.unpack_from(f"<{count}I", buffer, table_offset)
    for record_index, record in enumerate(offsets):
        layout = MES_TRADE_LAYOUT.get(record_index)
        if not layout:
            continue
        quad_count, quad_offset = struct.unpack_from("<II", buffer, record)
        infos = []
        for index in range(quad_count):
            start = quad_offset + index * 20
            fields = struct.unpack_from("<HHhhhhHHHH", buffer, start)
            _flags_a, _flags_b, _qx, _qy, qw, qh, qu, qv, _tw, _th = fields
            rect = (qu, qv, abs(qw), abs(qh))
            infos.append((start, rect))
        widths = []
        for rect, _gap in layout:
            left, right = ink[rect]
            widths.append(right - left)
        total = sum(widths) + sum(gap for _rect, gap in layout[1:])
        cursor = -(total // 2)
        for slot, (rect, gap) in enumerate(layout):
            if slot:
                cursor += gap
            left, right = ink[rect]
            if right > left:
                quad_x = cursor - left
                for start, quad_rect in infos:
                    if quad_rect == rect:
                        struct.pack_into("<h", buffer, start + 4, quad_x)
                        break
            cursor += right - left
    return bytes(buffer)


def build_texture_patches(rom: Rom) -> dict[str, object]:
    from .fontpatch import build_font_patches

    font = load_font(rom)
    nitro = load_nitro_font(rom)
    patches: list[dict[str, object]] = list(build_font_patches(rom))
    for rom_file, add_data, members in iter_paz_archives(rom):
        targets = []
        if "menu_card.tex" in members:
            targets.append(("menu_card.tex", edit_menu_card, font, nitro))
        if "button3D.tex" in members:
            targets.append(("button3D.tex", edit_button3d, nitro))
        if "mes_trade.tex" in members:
            original = read_member(add_data, "mes_trade.tex")
            edited = edit_mes_trade(original, nitro)
            patches.append(
                {
                    "paz": rom_file.name,
                    "file_id": rom_file.id,
                    "member": "mes_trade.tex",
                    "bytes": [[i, v] for i, v in enumerate(edited) if v != original[i]],
                }
            )
            if "mes_trade.spr3d" in members:
                original_spr = read_member(add_data, "mes_trade.spr3d")
                edited_spr = edit_mes_trade_spr3d(original_spr, edited)
                patches.append(
                    {
                        "paz": rom_file.name,
                        "file_id": rom_file.id,
                        "member": "mes_trade.spr3d",
                        "bytes": [[i, v] for i, v in enumerate(edited_spr) if v != original_spr[i]],
                    }
                )
        if "err_connect.tex" in members:
            targets.append(("err_connect.tex", edit_err_connect, nitro))
        if "menu_card2.tex" in members:
            targets.append(("menu_card2.tex", edit_menu_card2, nitro))
        if "select3D.tex" in members:
            targets.append(("select3D.tex", edit_select3d, nitro))
        if "CF_scanUP01.tex" in members:
            targets.append(("CF_scanUP01.tex", edit_cf_scanup01, nitro))
        if "photo_UP.char" in members:
            targets.append(("photo_UP.char", edit_photo_up_char, nitro))
        if "mes_scan.tex" in members:
            targets.append(("mes_scan.tex", edit_mes_scan, nitro))
        if "mmenu_under0.tex" in members:
            targets.append(("mmenu_under0.tex", edit_mmenu_under0, nitro))
        if "spotname01.tex" in members:
            targets.append(("spotname01.tex", edit_spotname01, nitro))
            if "spotname01.spr3d" in members:
                original_spr = read_member(add_data, "spotname01.spr3d")
                edited_spr = edit_spotname01_spr3d(original_spr)
                patches.append(
                    {
                        "paz": rom_file.name,
                        "file_id": rom_file.id,
                        "member": "spotname01.spr3d",
                        "bytes": [[i, v] for i, v in enumerate(edited_spr) if v != original_spr[i]],
                    }
                )
        if "story_map0.tex" in members:
            original = read_member(add_data, "story_map0.tex")
            edited = edit_story_map0(original, nitro)
            patches.append(
                {
                    "paz": rom_file.name,
                    "file_id": rom_file.id,
                    "member": "story_map0.tex",
                    "bytes": [[i, v] for i, v in enumerate(edited) if v != original[i]],
                }
            )
            if "story_map0.spr3d" in members:
                original_spr = read_member(add_data, "story_map0.spr3d")
                edited_spr = edit_story_map0_spr3d(original_spr)
                patches.append(
                    {
                        "paz": rom_file.name,
                        "file_id": rom_file.id,
                        "member": "story_map0.spr3d",
                        "bytes": [[i, v] for i, v in enumerate(edited_spr) if v != original_spr[i]],
                    }
                )
        for member, editor, *editor_args in targets:
            original = read_member(add_data, member)
            edited = editor(original, *editor_args)
            diff = [[index, value] for index, value in enumerate(edited) if value != original[index]]
            patches.append(
                {
                    "paz": rom_file.name,
                    "file_id": rom_file.id,
                    "member": member,
                    "bytes": diff,
                }
            )
        for member in sorted(members):
            if member not in TUTORIAL_SCREENS:
                match = re.fullmatch(r"ver([1-9])_title\.char", member)
            else:
                match = None
            if member in TUTORIAL_SCREENS:
                original = read_member(add_data, member)
                edited = edit_tutorial_scr(original, member)
            elif match is not None:
                original = read_member(add_data, member)
                edited = edit_ver_title_char(original, int(match.group(1)))
            elif member == "freeride_cardgetBG.tex":
                original = read_member(add_data, member)
                edited = edit_freeride_cardget_bg(original)
            elif member in ("key.char", "key_blank.char"):
                original = read_member(add_data, member)
                edited = edit_keyboard_char(original)
            else:
                continue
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
