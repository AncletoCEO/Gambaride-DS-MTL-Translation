"""Menu texture edits: redraw labels with the game font and export byte patches."""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from .font import load_font, load_nitro_font, stamp_text
from .paz.add import read_member
from .paz.ganbaride import iter_paz_archives
from .rom import Rom
from .tex import fill_rect, parse, parse_4bpp, replace_pixels, set_index, set_texel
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
    (0, 96, 20, 16, "ALL"),
    (32, 96, 40, 16, "CARDS"),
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
    (228, 172, 28, 12, "RID"),
    (96, 184, 36, 12, "CRIT"),
    (100, 100, 36, 12, "SPEC"),
    (196, 184, 28, 12, "ALL"),
    (224, 184, 32, 12, "RAR."),
    (44, 228, 36, 12, "REG"),
]

# Unreferenced Japanese label in the small-font strip (no spr3d quad uses it); clear it.
MENU_CARD_CLEAR_RECTS: list[tuple[int, int, int, int]] = [
    (157, 172, 69, 12),
    (132, 184, 36, 12),
    (168, 184, 28, 12),
    (16, 228, 28, 12),
]

MENU_CARD_SLICED_HEADER: tuple[list[tuple[int, int, int, int]], str] = (
    [(240, 0, 16, 16), (240, 16, 16, 16), (240, 32, 16, 16), (240, 48, 8, 16)],
    "SEND",
)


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
    (192, 240, 0, 15, [("Play Match", 1, 62), ("Buy a Card", 68, 90), ("Purchase", 168, 70)]),
    (208, 240, 0, 15, [("Hard", 2, 58), ("Normal", 70, 40), ("Easy", 116, 44), ("Game", 170, 66)]),
    (224, 224, 0, 15, [("Difficulty", 2, 50), ("Set opponent strength!", 60, 158)]),
    (240, 144, 0, 15, [("Choose difficulty", 1, 140)]),
]

ERR_CONNECT_TOP_BOX = (0, 32, 200, 15, 0, 15, (4, 31), "One moment...")
ERR_CONNECT_BOTTOM_BOX = (0, 47, 200, 17, 8, 15, (2, 47), "Lost connection to opponent!")

MENU_CARD2_LINES: list[tuple[int, int, int, int, str]] = [
    (224, 32, 32, 12, "RIDER"),
    (188, 36, 36, 12, "FINISHER"),
    (224, 44, 28, 12, "SKILL"),
    (204, 48, 20, 12, "MOVE"),
    (204, 60, 20, 12, "VIEW"),
    (224, 56, 32, 12, "ATTACK"),
    (224, 68, 32, 12, "DEFENSE"),
    (200, 80, 8, 12, ""),
    (216, 80, 40, 12, "STAMINA"),
    (200, 92, 20, 12, "VIEW"),
    (220, 92, 36, 12, "REAR"),
    (216, 104, 40, 12, "RARITY"),
    (160, 116, 28, 12, "EFFECT"),
    (220, 116, 36, 12, "TYPE"),
    (160, 128, 32, 16, "CARD"),
    (192, 128, 64, 16, "NOT OWNED"),
    (200, 144, 56, 16, "OWNED"),
    (80, 148, 44, 12, "SPECIAL"),
    (128, 148, 24, 12, "CARD"),
    (152, 148, 36, 12, "INFO"),
    (80, 160, 32, 16, "YES"),
    (192, 160, 64, 16, "YOUR CARDS"),
    (64, 176, 48, 16, "NO"),
    (176, 176, 80, 16, "RIVAL CARDS"),
    (0, 192, 244, 16, "Charge in! Watch your foe! Guard up!"),
    (0, 208, 192, 16, "Blast the foe! Leave support to me!"),
    (192, 208, 34, 16, "SEC"),
    (160, 240, 32, 16, "VIEW"),
]

SELECT3D_LINES: list[tuple[int, int, int, int, int, int, tuple[str, int, int]]] = [
    (0, 40, 130, 15, 0, 15, ("Freeride Mode", 2, 126)),
    (0, 97, 150, 14, 0, 15, ("Not enough GP!", 2, 146)),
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
    (0, 272, 52, 16, " CARDS?"),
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
    (0, 480, 72, 16, "CARRY OVER"),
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
    (128, 416, 120, 16, "GP INCREASED"),
    (192, 464, 56, 16, "COMPLETE"),
]


# Text rects from spotname01.spr3d; overlapping quads are resolved in the spr3d.
SPOTNAME01_RECTS: list[tuple[int, int, int, int, str]] = [
    (212, 24, 44, 12, "STAMINA"),
    (212, 36, 44, 12, "ATTACK"),
    (212, 48, 44, 12, "DEFENSE"),
    (212, 60, 44, 12, "FINISHER"),
    (144, 36, 36, 12, "HALL"),
    (204, 72, 40, 8, "ACCEL FORM"),
    (120, 80, 52, 12, "SUBSTATION"),
    (172, 80, 36, 12, "SHRINE"),
    (208, 80, 48, 12, "FLOODWAY"),
    (0, 96, 68, 8, "CYCLONE JOKER"),
    (68, 96, 51, 8, "XTREME RISING"),
    (120, 92, 36, 12, "PARK"),
    (156, 92, 44, 12, "SAIKYO"),
    (200, 92, 20, 12, "STN"),
    (220, 92, 24, 12, "ALLEY"),
    (0, 104, 35, 12, "TOURNEY"),
    (60, 104, 68, 12, "JONAN"),
    (128, 104, 28, 12, "GAME"),
    (156, 104, 32, 12, "CENTER"),
    (220, 104, 28, 12, "TV"),
    (0, 116, 56, 12, "DELICIOSSO"),
    (140, 116, 38, 12, "SENSEI"),
    (56, 116, 52, 12, "SHOPPING"),
    (108, 116, 32, 12, "CORNER"),
    (180, 116, 36, 12, "OFFICE"),
    (216, 116, 36, 12, "LAWYER"),
    (216, 164, 40, 12, "POWER"),
    (220, 176, 24, 12, "STN"),
    (156, 176, 64, 12, "BIG ARENA"),
    (140, 192, 36, 12, "KONOMI"),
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
    (80, 92, 32, 12, "HALL"),
    (112, 92, 76, 12, "TOURNEY HQ"),
    (204, 92, 30, 12, "PLANT"),
    (16, 104, 24, 12, "PARK"),
    (40, 104, 28, 12, "MARINE"),
    (68, 104, 44, 12, "TOY SHOP"),
    (112, 104, 32, 12, "SCHOOL"),
    (144, 104, 32, 12, "INN"),
    (176, 104, 40, 12, "GROUND"),
    (16, 116, 48, 12, "FLOODWAY"),
    (64, 116, 20, 12, "NORTH"),
    (84, 116, 20, 12, "UP"),
    (104, 116, 20, 12, "DOWN"),
    (124, 116, 20, 12, "RIGHT"),
    (144, 116, 28, 12, "LEFT"),
    (172, 116, 56, 12, "AMUSEMENT"),
    (16, 128, 24, 12, "STN"),
    (72, 128, 76, 12, "SHOPPING CENTER"),
    (148, 128, 56, 12, "DELICIOSSO"),
    (204, 128, 28, 12, "AREA"),
    (16, 140, 40, 12, "SENSEI"),
    (92, 140, 36, 12, "LAWYER"),
    (128, 140, 40, 12, "POWER"),
    (168, 140, 64, 12, "BIG ARENA"),
    (56, 140, 35, 12, "OFFICE"),
    (16, 152, 60, 12, "LAB"),
    (76, 152, 68, 12, "JONAN"),
    (144, 152, 28, 12, "GAME"),
    (172, 152, 32, 12, "CENTER"),
    (204, 152, 28, 12, "TV"),
    (16, 164, 52, 12, "POWER SUB"),
    (68, 164, 36, 12, "SHRINE"),
    (104, 164, 36, 12, "PARK"),
    (140, 164, 64, 12, "SAIKYO STN"),
    (204, 164, 24, 12, "ALLEY"),
    (0, 192, 84, 12, "SAIKYO CITY"),
    (84, 192, 60, 12, "OFFICE AREA"),
    (144, 192, 72, 12, "RESIDENTIAL"),
    (0, 204, 52, 12, "MAIN ST"),
    (52, 204, 44, 12, "SUBURBS"),
    (96, 204, 44, 12, "BAYSIDE"),
    (140, 204, 44, 12, "HARBOR"),
]

# White-box labels with black text (background index 15, text index 1).
STORY_MAP0_DARK_RECTS: list[tuple[int, int, int, int, str]] = [
    (184, 208, 28, 8, "NEXT"),
    (104, 216, 80, 8, "DATA SAVED!"),
    (184, 216, 44, 8, "END"),
]



# (x, y, width, height, bg, color, (text, tx, ty, max_width, max_height, prefer_pil))
CF_SCANUP01_LINES: list[
    tuple[int, int, int, int, int, int, tuple[str, int, int, int, int, bool]]
] = [
    (0, 20, 55, 11, 0, 15, ("Stamina", 2, 18, 50, 14, False)),
    (0, 36, 45, 11, 0, 15, ("Attack", 2, 34, 42, 14, False)),
    (0, 52, 45, 11, 0, 15, ("Defense", 2, 50, 42, 14, False)),
    (0, 68, 45, 11, 0, 15, ("Finisher", 2, 66, 42, 14, False)),
    (50, 35, 30, 13, 0, 15, ("UP", 52, 33, 28, 14, False)),
    (3, 114, 25, 13, 0, 15, ("pcs", 5, 112, 21, 14, False)),
    (35, 114, 25, 13, 0, 15, ("left", 37, 112, 21, 14, False)),
    (70, 113, 35, 13, 0, 15, ("sec", 72, 111, 31, 14, False)),
    (0, 131, 184, 18, 0, 15, ("Complete Scan Mode", 2, 131, 180, 18, True)),
]


def _nitro_ink_width(nitro, text: str) -> int:
    pen = 0
    right = 0
    for char in text:
        glyph = nitro.glyph(char)
        if glyph is not None:
            for row in glyph:
                for gx, value in enumerate(row):
                    if value:
                        right = max(right, pen + gx + 1)
        pen += nitro.advance(char)
    return right


def _dark_outline_index(texture) -> int:
    if texture.bpp == 4:
        max_index = min(len(texture.palette) - 1, 15)
    elif texture.bpp == 2:
        max_index = min(len(texture.palette) - 1, 3)
    else:
        max_index = min(len(texture.palette) - 1, texture.palette_index_mask or 255)
    best_index = 1 if max_index >= 1 else 0
    best_luma = None
    for index in range(1, max_index + 1):
        r, g, b = texture.palette[index]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        if best_luma is None or luma < best_luma:
            best_luma = luma
            best_index = index
    return best_index


_OUTLINE_NEIGHBORS = (
    (-1, -1), (0, -1), (1, -1),
    (-1, 0), (1, 0),
    (-1, 1), (0, 1), (1, 1),
)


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
    outline_index: int | None = None,
    auto_outline: bool = True,
) -> int:
    """Draw mixed-case text with NFTR when it fits, else with a scaled PIL font."""
    if auto_outline and outline_index is None:
        outline_index = _dark_outline_index(texture)

    def put(px: int, py: int, index: int) -> None:
        if x <= px < x + max_width and y <= py < y + max_height:
            set_index(pixels, texture, px, py, index)

    ink_width = _nitro_ink_width(font, text)
    if not prefer_pil and ink_width <= max_width:
        pen = x
        points = []
        for char in text:
            glyph = font.glyph(char)
            advance = font.advance(char)
            if glyph is not None:
                for gy, row in enumerate(glyph):
                    for gx, value in enumerate(row):
                        if value:
                            points.append((pen + gx, y + gy))
            pen += advance
        if outline_index is not None:
            for px, py in points:
                for dx, dy in _OUTLINE_NEIGHBORS:
                    put(px + dx, py + dy, outline_index)
        for px, py in points:
            put(px, py, color_index)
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
    points = []
    for py in range(canvas.height):
        for px in range(canvas.width):
            if canvas.getpixel((px, py)) >= 96:
                points.append((x + px - 1, offset_y + py))
    if outline_index is not None:
        for px, py in points:
            for dx, dy in _OUTLINE_NEIGHBORS:
                put(px + dx, py + dy, outline_index)
    for px, py in points:
        put(px, py, color_index)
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
        for x, y, width, height, text in (
            (128, 128, 128, 16, "CARD ADDED TO"),
            (192, 144, 40, 16, "BINDER!"),
        ):
            fill_rect(pixels, texture, x, y, width, height, 0)
            _stamp_box(
                pixels,
                texture,
                font,
                text,
                x + 1,
                y,
                max(1, width - 2),
                height,
                15,
                prefer_pil=True,
                align="center",
            )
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
        fill_rect(pixels, texture, 155, 240, 53, 16, 0)
        for x, y, width, height, text in MENU_CARD2_LINES:
            fill_rect(pixels, texture, x, y, width, height, 0)
            if not text:
                continue
            _stamp_box(
                pixels,
                texture,
                font,
                text,
                x + 2,
                y,
                max(1, width - 4),
                height,
                15,
                prefer_pil=True,
                align="center",
            )
        # Keep the original blue close button frame; remove its square icon
        # and print CLOSE inside the preserved interior.
        fill_rect(pixels, texture, 212, 244, 9, 9, 10)
        _stamp_box(
            pixels,
            texture,
            font,
            "CLOSE",
            214,
            244,
            36,
            9,
            15,
            shadow_index=1,
            prefer_pil=True,
            align="center",
        )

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
        fill_rect(pixels, texture, 232, 16, 24, 16, 0)
        fill_rect(pixels, texture, 240, 32, 16, 24, 0)
        # Clear the shared KAMEN RIDER W rect once: records crop it at 112px
        # (KAMEN RIDER W) or 128px (KAMEN RIDER W'S).
        fill_rect(pixels, texture, 112, 32, 144, 16, 0)
        _stamp_fitted(pixels, texture, font, "KAMEN RIDER W", 114, 31, 108, 15)
        _stamp_fitted(pixels, texture, font, "'S", 225, 31, 14, 15)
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
                    u + 2,
                    v,
                    max(1, width - 4),
                    15,
                    max_height=max(8, height - 2),
                    prefer_pil=True,
                )
            else:
                _stamp_fitted(
                    pixels,
                    texture,
                    font,
                    text,
                    u + 2,
                    v - 1,
                    max(1, width - 4),
                    15,
                )

    return _edit_4bpp_texture(data, 256, draw)


def edit_mmenu_under0(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        # "Ⓑ もどる" button: keep the B icon and its pill border (bg index 1).
        fill_rect(pixels, texture, 109, 211, 39, 18, 1)
        _stamp_fitted(pixels, texture, font, "BACK", 110, 210, 37, 15)
        fill_rect(pixels, texture, 184, 496, 8, 16, 0)
        for u, v, width, height, text in MMENU_UNDER0_RECTS:
            fill_rect(pixels, texture, u, v, width, height, 0)
            if not text:
                continue
            _stamp_fitted(
                pixels,
                texture,
                font,
                text,
                u + 2,
                v - 1,
                max(1, width - 4),
                15,
            )

    return _edit_4bpp_texture(data, 256, draw)


def edit_spotname01(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        fill_rect(pixels, texture, 0, 96, 120, 8, 0)
        for u, v, width, height, text in SPOTNAME01_RECTS:
            fill_rect(pixels, texture, u, v, width, height, 0)
            _stamp_fitted(
                pixels,
                texture,
                font,
                text,
                u + 1,
                v,
                max(1, width - 2),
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

        def paste_cells(cells, text, width):
            strip = _render_text_strip(text, width, width, 12)
            for index, (cx, cy) in enumerate(cells):
                fill_rect(pixels, texture, cx, cy, 12, 12, 0)
                _blit_strip(pixels, texture, strip, cx, cy, index * 12, 0, 12, 12)

        paste_cells([(0, 176), (16, 176), (32, 176)], "LIGHT", 36)
        paste_cells([(192, 208), (204, 208)], "NEW", 24)
        paste_cells([(192, 220), (204, 220), (216, 220), (228, 220)], "RYUKI", 48)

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
            elif record_index in (89, 92, 93) and rect in ((24, 128, 12, 12), (112, 152, 13, 12)):
                # しん1ごう / しん2ごう: hide the kana suffix cells; they are shared
                # with the name glyph grid and cannot be repainted safely.
                struct.pack_into("<h", buffer, start + 4, 1000)
            elif record_index == 109 and rect == (52, 96, 4, 8):
                # Final ト of the long form name; the English label replaces it.
                struct.pack_into("<h", buffer, start + 4, 1000)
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
                u + 1,
                v,
                max(1, width - 2),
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
                u + 1,
                v,
                max(1, width - 2),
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
    x0, y0, x1, y1 = 20, 42, 236, 164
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
    from PIL import ImageFont

    text = "CARD OUTLET"

    def draw(picture, draw):
        for y in range(54, 75):
            left = picture.getpixel((20, y))
            right = picture.getpixel((240, y))
            for x in range(116, 221):
                if y > 70 and x < 164:
                    continue
                ratio = (x - 20) / 220.0
                color = tuple(
                    round(left[channel] * (1.0 - ratio) + right[channel] * ratio)
                    for channel in range(3)
                )
                draw.point((x, y), fill=color)
        face = None
        box = None
        for size in range(30, 7, -1):
            candidate = ImageFont.load_default(size=size)
            bounds = candidate.getbbox(text)
            if bounds[2] - bounds[0] <= 148 and bounds[3] - bounds[1] <= 28:
                face, box = candidate, bounds
                break
        if face is None or box is None:
            face = ImageFont.load_default(size=12)
            box = face.getbbox(text)
        tw = box[2] - box[0]
        th = box[3] - box[1]
        draw.rounded_rectangle(
            (42, -24, 214, 59),
            radius=28,
            fill=(8, 74, 197),
            outline=(238, 238, 246),
            width=3,
        )
        draw.rounded_rectangle(
            (47, -19, 209, 55),
            radius=23,
            outline=(74, 148, 246),
            width=1,
        )
        tx = (256 - tw) // 2 - box[0]
        ty = 28 - th // 2 - box[1]
        draw.text(
            (tx, ty),
            text,
            font=face,
            fill=(255, 255, 255),
            stroke_width=2,
            stroke_fill=(8, 40, 110),
        )

    return _edit_indexed_with_pil(data, draw)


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
    start_x = x + max(0, (width - ink_width) // 2)
    stamp_y = y - 2
    outline_index = _dark_outline_index(texture)

    def put(px: int, py: int, index: int) -> None:
        if x <= px < x + width and y <= py < y + height:
            set_index(pixels, texture, px, py, index)

    points = []
    pen = start_x
    for char in text:
        glyph = nitro.glyph(char)
        advance = nitro.advance(char)
        if glyph is not None:
            for gy in range(nitro.cell_height):
                row = glyph[gy]
                for gx in range(nitro.cell_width):
                    if row[gx]:
                        points.append((pen + gx, stamp_y + gy))
        pen += advance
    for px, py in points:
        for dx, dy in _OUTLINE_NEIGHBORS:
            put(px + dx, py + dy, outline_index)
    for px, py in points:
        put(px + 1, py + 1, 1)
    for px, py in points:
        put(px, py, color_index)


def _stamp_glyph_text(
    pixels: bytearray,
    texture,
    font,
    text: str,
    x: int,
    y: int,
    width: int,
    height: int,
    color_index: int = 15,
    *,
    outline_index: int | None = None,
) -> None:
    from .textfmt import to_fullwidth

    if outline_index is None:
        outline_index = _dark_outline_index(texture)

    def put(px: int, py: int, index: int) -> None:
        if x <= px < x + width and y <= py < y + height:
            set_index(pixels, texture, px, py, index)

    points = []
    for position, char in enumerate(to_fullwidth(text)):
        glyph = font.glyph(char)
        if glyph is None:
            continue
        for gy, row in enumerate(glyph):
            for gx, value in enumerate(row):
                if value:
                    points.append((x + position * 16 + gx, y + gy))
    for px, py in points:
        for dx, dy in _OUTLINE_NEIGHBORS:
            put(px + dx, py + dy, outline_index)
    for px, py in points:
        put(px, py, color_index)


def _stamp_sliced_label(pixels: bytearray, texture, font, rects, text: str) -> None:
    total_width = sum(width for _x, _y, width, _height in rects)
    strip = _render_text_strip(text, total_width, total_width, 16)
    offset = 0
    for x, y, width, height in rects:
        fill_rect(pixels, texture, x, y, width, height, 0)
        for yy in range(min(height, 16)):
            for xx in range(width):
                if offset + xx < total_width and strip[yy][offset + xx]:
                    set_index(pixels, texture, x + xx, y + yy, 15)
        offset += width


def edit_menu_card(data: bytes, font, nitro) -> bytes:
    texture = parse(data)
    pixels = bytearray(texture.pixels)
    for x, y, width, height, text in MENU_CARD_LABELS:
        fill_rect(pixels, texture, x, y, width, height, 0)
        if 16 * len(text) <= width:
            offset = 1 if 16 * len(text) + 1 <= width else 0
            _stamp_glyph_text(pixels, texture, font, text, x + offset, y, width - offset, height, 15)
        else:
            _stamp_box(
                pixels,
                texture,
                nitro,
                text,
                x,
                y,
                width,
                height,
                15,
                prefer_pil=True,
                align="center",
            )
    for x, y, width, height, text in MENU_CARD_SMALL_LABELS:
        color = _dominant_bright_index(texture, x, y, width, height)
        fill_rect(pixels, texture, x, y, width, height, 0)
        _stamp_small_label(pixels, texture, nitro, text, x, y, width, height, color)
    for x, y, width, height in MENU_CARD_CLEAR_RECTS:
        fill_rect(pixels, texture, x, y, width, height, 0)
    for x, y, width, text in (
        (132, 184, 32, "SWAP"),
        (170, 184, 24, "DEL"),
        (16, 228, 28, "BACK"),
    ):
        _stamp_box(
            pixels,
            texture,
            nitro,
            text,
            x,
            y,
            width,
            12,
            15,
            prefer_pil=True,
            align="center",
        )
    fill_rect(pixels, texture, 0, 216, 72, 11, 0)
    for x, width, text in ((1, 32, "SORT"), (39, 31, "BINDER")):
        _stamp_box(
            pixels,
            texture,
            nitro,
            text,
            x,
            216,
            width,
            11,
            15,
            prefer_pil=True,
            align="center",
        )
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


# ---------------------------------------------------------------------------
# Missing UI pass: story help screens, player stats, battle HUD and backup.
# ---------------------------------------------------------------------------

STORY_GLYPH_CHARSET = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789"
    ".,!?'\"-/:()&+"
)

STORY_HELP_LINES: dict[str, list[tuple[str, int]]] = {
    "story_scr4.scr": [
        ("TOUCH OR PAD", 8),
        ("TO SELECT.", 8),
        ("TOUCH AGAIN", 8),
        ("OR PRESS A", 8),
        ("TO CONFIRM!", 8),
    ],
    "story_scr5.scr": [
        ("CHOOSE PLAYER", 8),
        ("DATA. FIRST?", 8),
        ("START NEW GAME.", 8),
    ],
    "story_scr6.scr": [
        ("CHOOSE MODE.", 8),
    ],
    "story_scr7.scr": [
        ("PLAY THE STORY", 8),
        ("THROUGH CARD", 8),
        ("BATTLES.", 8),
        ("PASSWORDS SHOW", 8),
        ("SOMETHING!", 8),
    ],
    "story_scr8.scr": [
        ("DEEP GANBARIDE", 8),
        ("MODE. BATTLE", 8),
        ("YOUR FRIENDS!", 8),
    ],
    "story_scr9.scr": [
        ("ORGANIZE AND", 8),
        ("TRADE CARDS.", 8),
    ],
}

# (tile row, text, default bank, optional (substring, bank) emphasis)
STORY_SCR11_LINES: list[tuple[int, str, int, tuple[str, int] | None]] = [
    (2, "SCAN ENERGY!", 9, None),
    (5, "L/R - ZOOM", 8, None),
    (7, "PAD - MOVE VIEW", 8, None),
    (9, "A - SCAN", 8, None),
    (12, "SCAN HEAD AND", 8, None),
    (14, "TORSO LARGE", 8, ("LARGE", 10)),
    (16, "AND CLEARLY!", 8, ("CLEARLY!", 10)),
    (18, "GET CLOSER AND", 8, None),
    (20, "ENERGY APPEARS!", 8, ("ENERGY", 9)),
]

STORY_SPR0_LABELS: list[tuple[int, int, int, int, str, int, int, str]] = [
    # x, y, width, height, text, fill index, shadow index, alignment
    (143, 0, 48, 18, "STAMINA", 15, 11, "left"),
    (192, 0, 24, 16, "SET", 15, 11, "left"),
    (143, 17, 48, 17, "ATTACK", 15, 11, "left"),
    (191, 17, 41, 17, "ALL", 15, 11, "left"),
    (143, 33, 48, 16, "DEFENSE", 15, 11, "left"),
    (191, 33, 34, 16, "WEEK", 15, 11, "left"),
    (143, 48, 42, 17, "FINISHER", 15, 11, "left"),
    (185, 112, 63, 16, "COMPLETE", 15, 11, "center"),
    (185, 128, 63, 16, "COMPLETE", 12, 2, "center"),
    (160, 240, 44, 16, "LIGHT", 12, 11, "left"),
]

STORY_SPR0_CLEAR_RECTS: list[tuple[int, int, int, int]] = [
    (216, 0, 24, 16),
]

VS_FONT_LABELS: list[tuple[int, int, int, int, str]] = [
    (0, 0, 60, 16, "STAMINA"),
    (0, 16, 45, 16, "ATTACK"),
    (0, 32, 46, 16, "DEFENSE"),
    (0, 48, 46, 16, "FINISHER"),
]

VS2P_INFO_LINES: list[tuple[int, int, int, int, str]] = [
    (0, 0, 160, 16, "Waiting for opponent..."),
    (0, 16, 160, 16, "Connection lost."),
    (0, 32, 160, 16, "Press a button"),
    (0, 48, 160, 16, "to return to menu."),
]

BACKUP_LINES: list[tuple[int, int, int, int, str]] = [
    (0, 0, 256, 16, "Could not save data."),
    (0, 16, 256, 16, "Turn off power, then reinsert card."),
    (0, 48, 256, 16, "Could not load data."),
]

STRATEGY_LABELS: list[tuple[int, int, int, int, str, int]] = [
    # x, y, width, height, text, alignment (0 left, 1 center)
    (63, 81, 66, 19, "PRESS", 1),
    (62, 106, 51, 18, "MASH!", 1),
    (62, 129, 48, 19, "NOW!", 1),
    (113, 115, 142, 17, "PICK STRATEGY!", 1),
    (114, 139, 141, 17, "STOP THE SLOTS!", 1),
    (178, 176, 78, 16, "MEMORY CHANGE", 1),
    (178, 192, 78, 16, "SPECIAL SCAN", 1),
    (178, 208, 78, 16, "FINISHER!!", 1),
    (178, 224, 78, 16, "W RIDER FINISH!", 1),
    (178, 240, 78, 16, "DO NOTHING", 1),
]


def _ink_metrics_nitro(nitro, text: str) -> tuple[int, int, int, int, int]:
    pen = 0
    min_x = None
    max_x = 0
    min_y = None
    max_y = 0
    for char in text:
        glyph = nitro.glyph(char)
        advance = nitro.advance(char)
        if glyph is not None:
            for gy, row in enumerate(glyph):
                for gx, value in enumerate(row):
                    if value:
                        px = pen + gx
                        if min_x is None or px < min_x:
                            min_x = px
                        if px + 1 > max_x:
                            max_x = px + 1
                        if min_y is None or gy < min_y:
                            min_y = gy
                        if gy + 1 > max_y:
                            max_y = gy + 1
        pen += advance
    if min_x is None:
        return 0, 0, 0, 0, pen
    return min_x, max_x, min_y, max_y, pen


def _stamp_box(
    pixels: bytearray,
    texture,
    nitro,
    text: str,
    x: int,
    y: int,
    width: int,
    height: int,
    color_index: int = 15,
    *,
    shadow_index: int | None = None,
    prefer_pil: bool = False,
    align: str = "left",
    outline_index: int | None = None,
    auto_outline: bool = True,
) -> None:
    """Draw text clipped to a box, using NFTR if it fits, else a PIL font."""
    if not text:
        return
    if auto_outline and outline_index is None:
        outline_index = _dark_outline_index(texture)

    def put(px: int, py: int, index: int) -> None:
        if x <= px < x + width and y <= py < y + height:
            set_index(pixels, texture, px, py, index)

    def emit(points: list[tuple[int, int]]) -> None:
        if outline_index is not None:
            for px, py in points:
                for dx, dy in _OUTLINE_NEIGHBORS:
                    put(px + dx, py + dy, outline_index)
        if shadow_index is not None:
            for px, py in points:
                put(px + 1, py + 1, shadow_index)
        for px, py in points:
            put(px, py, color_index)

    min_x, max_x, min_y, max_y, _pen = _ink_metrics_nitro(nitro, text)
    ink_w = max_x - min_x
    ink_h = max_y - min_y
    if not prefer_pil and ink_w and ink_w <= width and ink_h <= height:
        dx = x + ((width - ink_w) // 2 if align == "center" else 0) - min_x
        dy = y + (height - ink_h) // 2 - min_y
        pen = dx
        points = []
        for char in text:
            glyph = nitro.glyph(char)
            advance = nitro.advance(char)
            if glyph is not None:
                for gy, row in enumerate(glyph):
                    for gx, value in enumerate(row):
                        if value:
                            points.append((pen + gx, dy + gy))
            pen += advance
        emit(points)
        return

    from PIL import Image, ImageDraw, ImageFont

    chosen = None
    for size in range(max(height + 2, 6), 4, -1):
        face = ImageFont.load_default(size=size)
        bbox = face.getbbox(text)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        if tw <= width and th <= height:
            chosen = (face, bbox, tw, th)
            break
    if chosen is None:
        face = ImageFont.load_default(size=5)
        bbox = face.getbbox(text)
        chosen = (face, bbox, max(1, bbox[2] - bbox[0]), max(1, bbox[3] - bbox[1]))
    face, bbox, tw, th = chosen
    canvas = Image.new("L", (max(1, tw + 2), max(1, th + 2)), 0)
    ImageDraw.Draw(canvas).text((1 - bbox[0], 1 - bbox[1]), text, font=face, fill=255)
    ox = x + max(0, (width - tw) // 2 if align == "center" else 0)
    oy = y + max(0, (height - th) // 2)
    points = []
    for py in range(canvas.height):
        for px in range(canvas.width):
            if canvas.getpixel((px, py)) >= 96:
                points.append((ox + px - 1, oy + py - 1))
    emit(points)


def _story_glyph_index(char: str) -> int:
    return STORY_GLYPH_CHARSET.index(char)


def _story_glyph_tile_base(index: int) -> int:
    return 512 + (index // 16) * 64 + (index % 16) * 2


def edit_story_scr0_char(data: bytes, nitro) -> bytes:
    texture = parse(data)
    pixels = bytearray(texture.pixels)
    fill_rect(pixels, texture, 0, 128, texture.width, texture.height - 128, 0)
    for index, char in enumerate(STORY_GLYPH_CHARSET):
        glyph = nitro.glyph(char)
        if glyph is None:
            continue
        cell_x = (index % 16) * 16
        cell_y = 128 + (index // 16) * 16
        min_x = None
        max_x = 0
        for row in glyph:
            for gx, value in enumerate(row):
                if value:
                    if min_x is None or gx < min_x:
                        min_x = gx
                    if gx + 1 > max_x:
                        max_x = gx + 1
        if min_x is None:
            continue
        ink_w = max_x - min_x
        ox = cell_x + (16 - ink_w) // 2 - min_x
        oy = cell_y

        def put(px: int, py: int, value: int) -> None:
            if cell_x <= px < cell_x + 16 and cell_y <= py < cell_y + 16:
                set_index(pixels, texture, px, py, value)

        for gy, row in enumerate(glyph):
            for gx, value in enumerate(row):
                if value:
                    put(ox + gx + 1, oy + gy + 1, 11)
        for gy, row in enumerate(glyph):
            for gx, value in enumerate(row):
                if value:
                    put(ox + gx, oy + gy, 15)
    return replace_pixels(data, bytes(pixels), image=texture)


def _write_story_line(
    entries: list[int],
    tile_row: int,
    text: str,
    default_bank: int,
    highlight: tuple[str, int] | None = None,
) -> None:
    start = max(1, (32 - 2 * len(text)) // 2)
    banks = [default_bank] * len(text)
    if highlight is not None:
        needle, highlight_bank = highlight
        found = text.find(needle)
        if found >= 0:
            for index in range(found, found + len(needle)):
                banks[index] = highlight_bank
    for index, char in enumerate(text):
        if char == " ":
            continue
        glyph_index = _story_glyph_index(char)
        base = _story_glyph_tile_base(glyph_index)
        flag = banks[index] << 12
        tx = start + index * 2
        entries[tile_row * 32 + tx] = base | flag
        entries[tile_row * 32 + tx + 1] = (base + 1) | flag
        entries[(tile_row + 1) * 32 + tx] = (base + 32) | flag
        entries[(tile_row + 1) * 32 + tx + 1] = (base + 33) | flag


def edit_story_scr(data: bytes, member: str) -> bytes:
    if member == "story_scr11.scr":
        specifications = [
            (row, text, default_bank, highlight)
            for row, text, default_bank, highlight in STORY_SCR11_LINES
        ]
    else:
        lines = STORY_HELP_LINES[member]
        total_rows = 2 * len(lines)
        if total_rows <= 8:
            start = 14 + (8 - total_rows) // 2
        else:
            start = 22 - total_rows
        specifications = [
            (start + index * 2, text, bank, None)
            for index, (text, bank) in enumerate(lines)
        ]
    entries = [95 | (8 << 12)] * 1024
    for tile_row, text, bank, highlight in specifications:
        _write_story_line(entries, tile_row, text, bank, highlight)
    output = bytearray(data)
    struct.pack_into("<1024H", output, 32, *entries)
    return bytes(output)


def _edit_4bpp_linear_texture(data: bytes, draw) -> bytes:
    texture = parse(data)
    pixels = bytearray(texture.pixels)
    draw(texture, pixels)
    return replace_pixels(data, bytes(pixels), image=texture)


def edit_story_spr0(data: bytes, nitro) -> bytes:
    def draw(texture, pixels):
        from PIL import Image, ImageDraw, ImageFont

        title_parts = [
            (0, 0, 80, 30, "CALENDAR"),
            (80, 0, 64, 30, "CARD"),
        ]
        chosen = None
        for size in range(32, 5, -1):
            face = ImageFont.load_default(size=size)
            boxes = [face.getbbox(text) for _x, _y, _w, _h, text in title_parts]
            if all(
                box[2] - box[0] <= width and box[3] - box[1] <= height
                for box, (_x, _y, width, height, _text) in zip(boxes, title_parts)
            ):
                chosen = (face, boxes)
                break
        if chosen is None:
            face = ImageFont.load_default(size=8)
            chosen = (face, [face.getbbox(text) for _x, _y, _w, _h, text in title_parts])
        face, boxes = chosen
        for (x, y, width, height, text), box in zip(title_parts, boxes):
            fill_rect(pixels, texture, x, y, width, height, 0)
            tw = box[2] - box[0]
            th = box[3] - box[1]
            canvas = Image.new("L", (max(1, tw + 2), max(1, th + 2)), 0)
            ImageDraw.Draw(canvas).text((1 - box[0], 1 - box[1]), text, font=face, fill=255)
            ox = x + max(0, (width - tw) // 2) - 1
            oy = y + max(0, (height - th) // 2) - 1
            for py in range(canvas.height):
                for px in range(canvas.width):
                    if canvas.getpixel((px, py)) < 96:
                        continue
                    for dx, dy in _OUTLINE_NEIGHBORS:
                        tx = ox + px + dx
                        ty = oy + py + dy
                        if x <= tx < x + width and y <= ty < y + height:
                            set_index(pixels, texture, tx, ty, _dark_outline_index(texture))
                    for index, offset in ((11, 1), (8, 0)):
                        tx = ox + px + offset
                        ty = oy + py + offset
                        if x <= tx < x + width and y <= ty < y + height:
                            set_index(pixels, texture, tx, ty, index)

        for x, y, width, height, text, fill, shadow, align in STORY_SPR0_LABELS:
            fill_rect(pixels, texture, x, y, width, height, 0)
            _stamp_box(
                pixels,
                texture,
                nitro,
                text,
                x,
                y,
                width,
                height,
                fill,
                shadow_index=shadow,
                prefer_pil=True,
                align=align,
            )
        for x, y, width, height in STORY_SPR0_CLEAR_RECTS:
            fill_rect(pixels, texture, x, y, width, height, 0)

    return _edit_4bpp_linear_texture(data, draw)


def edit_vs_font(data: bytes, nitro) -> bytes:
    def draw(texture, pixels):
        for x, y, width, height, text in VS_FONT_LABELS:
            fill_rect(pixels, texture, x, y, width, height, 0)
            _stamp_box(
                pixels,
                texture,
                nitro,
                text,
                x,
                y,
                width,
                height,
                15,
                shadow_index=1,
                prefer_pil=True,
                align="left",
            )

    return _edit_4bpp_linear_texture(data, draw)


def edit_vs2p_info0(data: bytes, nitro) -> bytes:
    def draw(texture, pixels):
        for x, y, width, height, text in VS2P_INFO_LINES:
            fill_rect(pixels, texture, x, y, width, height, 0)
            _stamp_box(
                pixels,
                texture,
                nitro,
                text,
                x,
                y,
                width,
                height,
                15,
                shadow_index=4,
                prefer_pil=True,
                align="left",
            )

    return _edit_4bpp_linear_texture(data, draw)


def edit_backup_tex(data: bytes, nitro) -> bytes:
    def draw(texture, pixels):
        for x, y, width, height, text in BACKUP_LINES:
            fill_rect(pixels, texture, x, y, width, height, 0)
            _stamp_box(
                pixels,
                texture,
                nitro,
                text,
                5,
                y,
                width - 10,
                height,
                15,
                align="left",
            )

    return _edit_4bpp_linear_texture(data, draw)


def edit_strategy(data: bytes, nitro) -> bytes:
    def draw(texture, pixels):
        fill_rect(pixels, texture, 64, 152, 16, 24, 0)
        for x, y, width, height, text, align in STRATEGY_LABELS:
            fill_rect(pixels, texture, x, y, width, height, 0)
            _stamp_box(
                pixels,
                texture,
                nitro,
                text,
                x,
                y,
                width,
                height,
                15,
                shadow_index=3,
                prefer_pil=True,
                align="center" if align else "left",
            )

    return _edit_4bpp_linear_texture(data, draw)


def edit_menu_lump(data: bytes, nitro) -> bytes:
    def draw(texture, pixels):
        fill_rect(pixels, texture, 96, 204, 160, 37, 0)
        _stamp_box(
            pixels,
            texture,
            nitro,
            "STOP THE ROULETTE!",
            98,
            208,
            156,
            24,
            15,
            shadow_index=2,
            prefer_pil=False,
            align="center",
        )

    return _edit_4bpp_linear_texture(data, draw)


def edit_story_photo0(data: bytes, nitro) -> bytes:
    def draw(texture, pixels):
        fill_rect(pixels, texture, 145, 34, 56, 12, 2)
        _stamp_box(
            pixels,
            texture,
            nitro,
            "SEND",
            145,
            34,
            56,
            12,
            3,
            prefer_pil=False,
            align="center",
        )

    return _edit_4bpp_linear_texture(data, draw)


def edit_title_under1_char(data: bytes, nitro) -> bytes:
    def draw(texture, pixels):
        fill_rect(pixels, texture, 17, 8, 120, 16, 0)
        _stamp_box(
            pixels,
            texture,
            nitro,
            "TOUCH TO START!",
            18,
            8,
            118,
            16,
            14,
            shadow_index=4,
            prefer_pil=True,
            align="center",
        )

    return _edit_4bpp_linear_texture(data, draw)


def _edit_indexed_with_pil(data: bytes, draw) -> bytes:
    from PIL import Image, ImageDraw

    texture = parse(data)
    original = Image.new("RGB", (texture.width, texture.height))
    for y in range(texture.height):
        for x in range(texture.width):
            original.putpixel((x, y), texture.rgb_at(x, y))
    picture = original.copy()
    draw(picture, ImageDraw.Draw(picture))
    pixels = bytearray(texture.pixels)
    cache: dict[tuple[int, int, int], int] = {}

    def nearest(rgb: tuple[int, int, int]) -> int:
        cached = cache.get(rgb)
        if cached is not None:
            return cached
        best_index = 0
        best_distance = None
        for index, color in enumerate(texture.palette):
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

    for y in range(texture.height):
        for x in range(texture.width):
            old = original.getpixel((x, y))
            new = picture.getpixel((x, y))
            if new != old:
                set_index(pixels, texture, x, y, nearest(new))
    return replace_pixels(data, bytes(pixels), image=texture)


def edit_ttl_logo0(data: bytes) -> bytes:
    from PIL import ImageFont

    def draw(picture, draw):
        draw.rectangle((0, 0, picture.width, picture.height), fill=(0, 0, 0))

        def fitted(text: str, max_width: int, max_height: int, start: int):
            for size in range(start, 5, -1):
                face = ImageFont.load_default(size=size)
                left, top, right, bottom = face.getbbox(text)
                if right - left <= max_width and bottom - top <= max_height:
                    return face, (left, top, right, bottom)
            face = ImageFont.load_default(size=5)
            return face, face.getbbox(text)

        def centered(text: str, center_x: int, center_y: int, max_width: int, max_height: int,
                     start: int, fill, stroke=None):
            face, box = fitted(text, max_width, max_height, start)
            tw = box[2] - box[0]
            th = box[3] - box[1]
            tx = center_x - tw // 2 - box[0]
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

        center = picture.width // 2
        centered("KAMEN RIDER BATTLE", center, 18, 212, 16, 20, (255, 220, 64), ((90, 16, 8), 1))
        centered("GANBARIDE", center, 57, 232, 38, 46, (255, 255, 255), ((196, 32, 16), 2))
        centered("CARD BATTLE WAR", center, 99, 196, 16, 20, (255, 220, 64), ((90, 16, 8), 1))

    return _edit_indexed_with_pil(data, draw)


def edit_select2d_char(data: bytes, font) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    def text_canvas(text: str, width: int, height: int, *, align: str = "center", pad_left: int = 0):
        face = None
        box = None
        for size in range(max(height + 2, 6), 4, -1):
            candidate = ImageFont.load_default(size=size)
            bounds = candidate.getbbox(text)
            if bounds[2] - bounds[0] <= width - pad_left and bounds[3] - bounds[1] <= height:
                face, box = candidate, bounds
                break
        if face is None or box is None:
            face = ImageFont.load_default(size=6)
            box = face.getbbox(text)
        tw = box[2] - box[0]
        th = box[3] - box[1]
        canvas = Image.new("L", (width, height), 0)
        if align == "left":
            draw_x = pad_left - box[0]
        else:
            draw_x = (width - tw) // 2 - box[0]
        draw_y = (height - th) // 2 - box[1]
        ImageDraw.Draw(canvas).text((draw_x, draw_y), text, font=face, fill=255)
        return canvas

    def draw(texture, pixels):
        outline_index = _dark_outline_index(texture)

        def blit_virtual(virtual, placements):
            for dst_x, dst_y, width, height, src_x, src_y in placements:
                fill_rect(pixels, texture, dst_x, dst_y, width, height, 0)
                points = []
                for yy in range(height):
                    for xx in range(width):
                        sx = src_x + xx
                        sy = src_y + yy
                        if 0 <= sx < virtual.width and 0 <= sy < virtual.height:
                            if virtual.getpixel((sx, sy)) >= 96:
                                points.append((dst_x + xx, dst_y + yy))
                for px, py in points:
                    for dx, dy in _OUTLINE_NEIGHBORS:
                        nx, ny = px + dx, py + dy
                        if dst_x <= nx < dst_x + width and dst_y <= ny < dst_y + height:
                            set_index(pixels, texture, nx, ny, outline_index)
                for px, py in points:
                    set_index(pixels, texture, px, py, 15)

        # Top-right B BACK button composed from five quads in rec 0.
        button = Image.new("L", (64, 24), 0)
        button_draw = ImageDraw.Draw(button)
        button_draw.rounded_rectangle((0, 1, 63, 22), radius=7, outline=255, width=2)
        button_text = text_canvas("B BACK", 60, 14)
        button.paste(button_text, (2, 5))
        blit_virtual(
            button,
            [
                (224, 0, 32, 16, 0, 0),
                (224, 24, 32, 8, 32, 0),
                (64, 208, 32, 8, 32, 8),
                (224, 16, 32, 8, 0, 16),
                (96, 208, 32, 8, 32, 16),
            ],
        )

        fill_rect(pixels, texture, 0, 76, 64, 18, 0)
        _stamp_box(
            pixels, texture, font, "IS SET", 0, 76, 64, 18, 15,
            prefer_pil=True, align="center",
        )

        # Big set labels (not part of the OAM animation rows).
        labels = [(0, 96, "SET 9")]
        for index, digit in enumerate(range(1, 5)):
            labels.append((index * 64, 128, f"SET {digit}"))
        for index, digit in enumerate(range(5, 9)):
            labels.append((index * 64, 160, f"SET {digit}"))
        for x, y, text in labels:
            fill_rect(pixels, texture, x, y, 64, 32, 0)
            _stamp_box(
                pixels, texture, font, text, x + 3, y, 58, 32, 15,
                prefer_pil=True, align="center",
            )

        # First status line: set prefix + digit cell + suffix. Digits (112..248,
        # 192..208) are preserved untouched.
        prefix = text_canvas("SET", 24, 16)
        blit_virtual(prefix, [(0, 192, 16, 16, 0, 0), (16, 192, 8, 16, 16, 0)])
        suffix = text_canvas("CARDS ARE ALL SET!", 188, 16, align="left", pad_left=4)
        blit_virtual(
            suffix,
            [
                (24, 192, 32, 16, 0, 0),
                (56, 192, 8, 16, 32, 0),
                (64, 192, 32, 16, 39, 0),
                (96, 192, 16, 16, 71, 0),
                (0, 80, 32, 16, 87, 0),
                (32, 80, 32, 16, 119, 0),
                (0, 208, 32, 8, 151, 0),
                (32, 208, 32, 8, 151, 8),
                (248, 192, 8, 16, 180, 0),
            ],
        )

        # Second status line from the five 8px-high OAM pieces.
        status = text_canvas("GAME BATTLE IS SET 9!", 123, 8, align="left")
        blit_virtual(
            status,
            [
                (88, 112, 32, 8, 0, 0),
                (64, 96, 32, 8, 27, 0),
                (96, 96, 16, 8, 59, 0),
                (64, 104, 32, 8, 75, 0),
                (96, 104, 16, 8, 107, 0),
            ],
        )

        # rec 39: bottom status strip (coming soon).
        coming = text_canvas("COMING SOON", 64, 16)
        blit_virtual(
            coming,
            [
                (128, 208, 32, 8, 0, 0),
                (160, 208, 32, 8, 32, 0),
                (192, 208, 32, 8, 0, 8),
                (224, 208, 32, 8, 32, 8),
            ],
        )

    return _edit_4bpp_linear_texture(data, draw)


def edit_cf_scan01_char(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        fill_rect(pixels, texture, 0, 126, 100, 17, 0)
        fill_rect(pixels, texture, 0, 143, 100, 17, 0)
        _stamp_box(
            pixels, texture, font, "SLIDE TO", 2, 126, 96, 17, 15,
            shadow_index=7, prefer_pil=True, align="left",
        )
        _stamp_box(
            pixels, texture, font, "SCAN CARD!", 2, 143, 96, 17, 15,
            shadow_index=7, prefer_pil=True, align="left",
        )

    return _edit_4bpp_linear_texture(data, draw)


def edit_photoview(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        for x, y, width, height, text in (
            (32, 32, 24, 16, "VIEW"),
            (56, 32, 32, 16, "BACK"),
            (88, 32, 64, 16, "SLIDESHOW"),
        ):
            fill_rect(pixels, texture, x, y, width, height, 0)
            _stamp_box(
                pixels, texture, font, text, x + 1, y, width - 2, height, 15,
                prefer_pil=True, align="center",
            )
        fill_rect(pixels, texture, 128, 127, 128, 18, 0)
        _stamp_box(
            pixels, texture, font, "CAN'T VIEW YET", 129, 127, 126, 18, 15,
            prefer_pil=True, align="left",
        )
        fill_rect(pixels, texture, 213, 212, 40, 14, 0)
        _stamp_box(
            pixels, texture, font, "BACK", 214, 212, 38, 14, 15,
            prefer_pil=True, align="center",
        )

    return _edit_4bpp_linear_texture(data, draw)


def edit_new_ver(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        fill_rect(pixels, texture, 0, 32, 96, 20, 0)
        _stamp_box(
            pixels, texture, font, "GANBARIDE", 0, 32, 96, 20, 15,
            prefer_pil=True, align="center",
        )
        fill_rect(pixels, texture, 120, 32, 136, 32, 0)
        _stamp_box(
            pixels, texture, font, "NOW RUNNING", 120, 32, 136, 32, 15,
            prefer_pil=True, align="center",
        )
        fill_rect(pixels, texture, 236, 0, 20, 32, 0)
        fill_rect(pixels, texture, 96, 32, 24, 32, 0)
        fill_rect(pixels, texture, 56, 52, 56, 12, 0)
        strip = _render_text_strip("SET", 28, 28, 24)
        fill_rect(pixels, texture, 0, 52, 28, 12, 0)
        _blit_strip(pixels, texture, strip, 0, 52, 0, 0, 28, 12)
        fill_rect(pixels, texture, 28, 52, 28, 12, 0)
        _blit_strip(pixels, texture, strip, 28, 52, 0, 12, 28, 12)

    return _edit_4bpp_linear_texture(data, draw)


def edit_sc040_09_00(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        fill_rect(pixels, texture, 0, 56, 48, 8, 0)
        _stamp_box(
            pixels, texture, font, "TEAM HP", 1, 56, 46, 8, 10,
            prefer_pil=True, align="center",
        )

    return _edit_4bpp_linear_texture(data, draw)


def edit_sc040_09_02(data: bytes, font) -> bytes:
    def draw(texture, pixels):
        fill_rect(pixels, texture, 168, 16, 48, 8, 0)
        _stamp_box(
            pixels, texture, font, "RIDE PWR +", 169, 16, 46, 8, 3,
            shadow_index=1, prefer_pil=True, align="center",
        )

    return _edit_4bpp_linear_texture(data, draw)


def edit_card_tradewin(data: bytes) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    texture = parse(data)
    pixels = bytearray(texture.pixels)
    lines = (
        (32, 192, 80, 16, "CARD NOT OWNED"),
        (32, 208, 64, 16, "RIVAL CARDS"),
        (32, 224, 64, 16, "YOUR CARDS"),
    )
    for x, y, width, height, text in lines:
        for yy in range(y, y + height):
            for xx in range(32, 128):
                set_texel(pixels, texture, xx, yy, 0, 0)
        face = None
        box = None
        for size in range(height + 1, 5, -1):
            candidate = ImageFont.load_default(size=size)
            bounds = candidate.getbbox(text)
            if bounds[2] - bounds[0] <= width - 2 and bounds[3] - bounds[1] <= height - 2:
                face, box = candidate, bounds
                break
        if face is None or box is None:
            face = ImageFont.load_default(size=8)
            box = face.getbbox(text)
        tw = box[2] - box[0]
        th = box[3] - box[1]
        canvas = Image.new("L", (max(1, tw + 2), max(1, th + 2)), 0)
        ImageDraw.Draw(canvas).text((1 - box[0], 1 - box[1]), text, font=face, fill=255)
        ox = x + (width - tw) // 2 - 1
        oy = y + (height - th) // 2 - 1
        for py in range(canvas.height):
            for px in range(canvas.width):
                if canvas.getpixel((px, py)) >= 96:
                    set_texel(pixels, texture, ox + px + 1, oy + py + 1, 1, 6)
        for py in range(canvas.height):
            for px in range(canvas.width):
                if canvas.getpixel((px, py)) >= 96:
                    set_texel(pixels, texture, ox + px, oy + py, 9, texture.alpha_mask)
    return replace_pixels(data, bytes(pixels), image=texture)


RIDER_NAME_LABELS: dict[str, tuple[str, str | None]] = {
    "ACC00": ("KAMEN RIDER ACCEL", None),
    "ACC01": ("KAMEN RIDER ACCEL", "TRIAL"),
    "AGT00": ("KAMEN RIDER AGITO", "GROUND FORM"),
    "AGT01": ("KAMEN RIDER AGITO", "TRINITY FORM"),
    "BLA00": ("KAMEN RIDER BLACK", None),
    "BLD00": ("KAMEN RIDER BLADE", None),
    "BLD01": ("KAMEN RIDER BLADE", "KING FORM"),
    "CJX00": ("KAMEN RIDER W", "CYCLONEJOKER XTREME"),
    "DC100": ("KAMEN RIDER DECADE", None),
    "DC101": ("DECADE KUUGA", None),
    "DC102": ("DECADE AGITO", None),
    "DC103": ("DECADE RYUKI", None),
    "DC104": ("DECADE FAIZ", None),
    "DC105": ("DECADE BLADE", None),
    "DC106": ("DECADE HIBIKI", None),
    "DC107": ("DECADE KABUTO", None),
    "DC108": ("DECADE DEN-O", None),
    "DC109": ("DECADE KIVA", None),
    "DC200": ("KAMEN RIDER DIEND", None),
    "DC300": ("KAMEN RIDER DECADE", "COMPLETE FORM"),
    "DEN00": ("KAMEN RIDER DEN-O", "SWORD FORM"),
    "DEN01": ("KAMEN RIDER DEN-O", "ROD FORM"),
    "DEN02": ("KAMEN RIDER DEN-O", "AX FORM"),
    "DEN03": ("KAMEN RIDER DEN-O", "GUN FORM"),
    "DEN04": ("KAMEN RIDER DEN-O", "LINER FORM"),
    "DEN10": ("KAMEN RIDER NEW DEN-O", "STRIKE FORM"),
    "DKB00": ("KAMEN RIDER DARK KABUTO", "RIDER FORM"),
    "FAZ00": ("KAMEN RIDER FAIZ", None),
    "FAZ10": ("KAMEN RIDER FAIZ", "ACCEL FORM"),
    "G3X00": ("KAMEN RIDER G3-X", None),
    "GAT00": ("KAMEN RIDER GATACK", "RIDER FORM"),
    "HIB00": ("KAMEN RIDER HIBIKI", None),
    "IKU00": ("KAMEN RIDER IXA", "BURST MODE"),
    "IKU03": ("KAMEN RIDER IXA", "SAVE MODE"),
    "IMM00": ("MOMOTAROS", None),
    "KAB00": ("KAMEN RIDER KABUTO", "RIDER FORM"),
    "KIV00": ("KAMEN RIDER KIVA", "KIVA FORM"),
    "KIV01": ("KAMEN RIDER KIVA", "GARULU FORM"),
    "KIV02": ("KAMEN RIDER KIVA", "BASSHAA FORM"),
    "KIV03": ("KAMEN RIDER KIVA", "DOGGA FORM"),
    "KIV04": ("KAMEN RIDER KIVA", "DOGABAKI FORM"),
    "KIZ00": ("KAMEN RIDER KAIXA", None),
    "KNI00": ("KAMEN RIDER KNIGHT", "FINAL VENT"),
    "KNI01": ("KAMEN RIDER KNIGHT", "SWORD VENT"),
    "KRW00": ("KAMEN RIDER W", "CYCLONEJOKER"),
    "KRW01": ("KAMEN RIDER W", "HEATMETAL"),
    "KRW02": ("KAMEN RIDER W", "LUNATRIGGER"),
    "KRW03": ("KAMEN RIDER W", "HEATJOKER"),
    "KRW04": ("KAMEN RIDER W", "LUNAJOKER"),
    "KRW05": ("KAMEN RIDER W", "CYCLONEMETAL"),
    "KRW06": ("KAMEN RIDER W", "LUNAMETAL"),
    "KRW07": ("KAMEN RIDER W", "CYCLONETRIGGER"),
    "KRW08": ("KAMEN RIDER W", "HEATTRIGGER"),
    "KRW10": ("KAMEN RIDER W", "FANGJOKER"),
    "KUG00": ("KAMEN RIDER KUUGA", "MIGHTY FORM"),
    "KUG03": ("KAMEN RIDER KUUGA", "DRAGON FORM"),
    "KUG05": ("KAMEN RIDER KUUGA", "PEGASUS FORM"),
    "KUG07": ("KAMEN RIDER KUUGA", "TITAN FORM"),
    "KUG10": ("KAMEN RIDER KUUGA", "RISING ULTIMATE (RED EYES)"),
    "KUG11": ("KAMEN RIDER KUUGA", "RISING ULTIMATE (BLACK EYES)"),
    "KVE00": ("KAMEN RIDER KIVA", "EMPEROR FORM"),
    "NDO00": ("KAMEN RIDER NEGA DEN-O", None),
    "OUJ00": ("KAMEN RIDER OUJA", None),
    "R1G00": ("KAMEN RIDER NEW 1", None),
    "R2G00": ("KAMEN RIDER NEW 2", None),
    "RX000": ("KAMEN RIDER BLACK RX", None),
    "RYG00": ("KAMEN RIDER RYUGA", "FINAL VENT"),
    "RYG01": ("KAMEN RIDER RYUGA", "SWORD VENT"),
    "RYU00": ("KAMEN RIDER RYUKI", "FINAL VENT"),
    "RYU01": ("KAMEN RIDER RYUKI", "SWORD VENT"),
    "RYU02": ("KAMEN RIDER RYUKI", "STRIKE VENT"),
    "SHA00": ("SHADOW MOON", None),
    "STR00": ("KAMEN RIDER STRONGER", None),
    "SUP00": ("KAMEN RIDER SUPER-1", "SUPER HAND"),
    "SYO00": ("SHOCKER RIDER", "NO. 1"),
    "SYO01": ("SHOCKER RIDER", "NO. 5"),
    "V3R00": ("KAMEN RIDER V3", None),
    "ZER00": ("KAMEN RIDER ZERONOS", "ALTAIR FORM"),
    "ZER01": ("KAMEN RIDER ZERONOS", "ZERO FORM"),
    "ZX000": ("KAMEN RIDER ZX", None),
}


def _rider_name_entries(member: str) -> tuple[str, str | None]:
    code = member.split("_", 1)[0]
    return RIDER_NAME_LABELS[code]


def _edit_rider_label_pil(data: bytes, member: str, *, bst: bool) -> bytes:
    from PIL import Image, ImageDraw, ImageFont

    texture = parse(data)
    pixels = bytearray(len(texture.pixels))
    main, form = _rider_name_entries(member)
    image = Image.new("RGB", (texture.width, texture.height), (0, 0, 0))
    draw = ImageDraw.Draw(image)

    def fitted(text: str, max_width: int, max_height: int, start: int):
        for size in range(start, 4, -1):
            face = ImageFont.load_default(size=size)
            left, top, right, bottom = face.getbbox(text)
            if right - left <= max_width and bottom - top <= max_height:
                return face, (left, top, right, bottom)
        face = ImageFont.load_default(size=5)
        return face, face.getbbox(text)

    def draw_line(text: str, center_x: int, top_y: int, max_width: int, max_height: int,
                  start: int, fill, stroke) -> int:
        face, box = fitted(text, max_width, max_height, start)
        tw = box[2] - box[0]
        th = box[3] - box[1]
        tx = center_x - tw // 2 - box[0]
        ty = top_y - box[1]
        stroke_width = 1 if face.size < 18 else 2
        draw.text(
            (tx, ty),
            text,
            font=face,
            fill=fill,
            stroke_width=stroke_width,
            stroke_fill=stroke,
        )
        return th

    if bst:
        text = main if form is None else f"{main} {form}"
        face, box = fitted(text, texture.width - 8, texture.height - 4, 15)
        tw = box[2] - box[0]
        th = box[3] - box[1]
        tx = (texture.width - tw) // 2 - box[0]
        ty = (texture.height - th) // 2 - box[1]
        draw.text(
            (tx, ty),
            text,
            font=face,
            fill=(255, 255, 255),
            stroke_width=1,
            stroke_fill=(205, 0, 90),
        )
    elif form is None:
        face, box = fitted(main, texture.width - 12, 42, 34)
        tw = box[2] - box[0]
        th = box[3] - box[1]
        draw.text(
            ((texture.width - tw) // 2 - box[0], (texture.height - th) // 2 - box[1]),
            main,
            font=face,
            fill=(255, 255, 255),
            stroke_width=2,
            stroke_fill=(220, 0, 20),
        )
    else:
        face1, box1 = fitted(main, texture.width - 12, 25, 24)
        face2, box2 = fitted(form, texture.width - 12, 23, 22)
        th1 = box1[3] - box1[1]
        th2 = box2[3] - box2[1]
        total = th1 + 2 + th2
        top = max(1, (texture.height - total) // 2)
        draw_line(main, texture.width // 2, top, texture.width - 12, 25, 24,
                  (255, 255, 255), (220, 0, 20))
        draw_line(form, texture.width // 2, top + th1 + 2, texture.width - 12, 23, 22,
                  (255, 255, 255), (220, 0, 20))

    cache: dict[tuple[int, int, int], int] = {}

    def nearest(rgb: tuple[int, int, int]) -> int:
        cached = cache.get(rgb)
        if cached is not None:
            return cached
        best_index = 0
        best_distance = None
        first_index = 1 if bst else 0
        for index in range(first_index, len(texture.palette)):
            color = texture.palette[index]
            distance = (
                (rgb[0] - color[0]) ** 2
                + (rgb[1] - color[1]) ** 2
                + (rgb[2] - color[2]) ** 2
            )
            if best_distance is None or distance <= best_distance:
                best_distance = distance
                best_index = index
        cache[rgb] = best_index
        return best_index

    rgb_source = image.load()
    for y in range(texture.height):
        for x in range(texture.width):
            rgb = rgb_source[x, y]
            if rgb == (0, 0, 0):
                continue
            set_index(pixels, texture, x, y, nearest(rgb))
    return replace_pixels(data, bytes(pixels), image=texture)


def edit_rider_nl(data: bytes, nitro, member: str) -> bytes:
    return _edit_rider_label_pil(data, member, bst=False)


def edit_rider_bst(data: bytes, nitro, member: str) -> bytes:
    return _edit_rider_label_pil(data, member, bst=True)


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
        if "select2D.char" in members:
            targets.append(("select2D.char", edit_select2d_char, nitro))
        if "CF_scan01.char" in members:
            targets.append(("CF_scan01.char", edit_cf_scan01_char, nitro))
        if "photoview.tex" in members:
            targets.append(("photoview.tex", edit_photoview, nitro))
        if "new_ver.tex" in members:
            targets.append(("new_ver.tex", edit_new_ver, nitro))
        if "sc040_09_00.tex" in members:
            targets.append(("sc040_09_00.tex", edit_sc040_09_00, nitro))
        if "sc040_09_02.tex" in members:
            targets.append(("sc040_09_02.tex", edit_sc040_09_02, nitro))
        if "card_tradewin.tex" in members:
            targets.append(("card_tradewin.tex", edit_card_tradewin))
        if "mes_scan.tex" in members:
            targets.append(("mes_scan.tex", edit_mes_scan, nitro))
        if "mmenu_under0.tex" in members:
            targets.append(("mmenu_under0.tex", edit_mmenu_under0, nitro))
        if "story_scr0.char" in members:
            targets.append(("story_scr0.char", edit_story_scr0_char, nitro))
        if "story_spr0.char" in members:
            targets.append(("story_spr0.char", edit_story_spr0, nitro))
        if "strategy.char" in members:
            targets.append(("strategy.char", edit_strategy, nitro))
        if "vs_font.char" in members:
            targets.append(("vs_font.char", edit_vs_font, nitro))
        if "menu_lump.char" in members:
            targets.append(("menu_lump.char", edit_menu_lump, nitro))
        if "vs2p_info0.char" in members:
            targets.append(("vs2p_info0.char", edit_vs2p_info0, nitro))
        if "backup.tex" in members:
            targets.append(("backup.tex", edit_backup_tex, nitro))
        if "story_photo0.tex" in members:
            targets.append(("story_photo0.tex", edit_story_photo0, nitro))
        if "title_under1.char" in members:
            targets.append(("title_under1.char", edit_title_under1_char, nitro))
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
        for member in sorted(members):
            if member.endswith("_NL.tex"):
                targets.append((member, edit_rider_nl, nitro, member))
            elif member.endswith("_bst.tex"):
                targets.append((member, edit_rider_bst, nitro, member))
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
            elif member in STORY_HELP_LINES or member == "story_scr11.scr":
                original = read_member(add_data, member)
                edited = edit_story_scr(original, member)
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
