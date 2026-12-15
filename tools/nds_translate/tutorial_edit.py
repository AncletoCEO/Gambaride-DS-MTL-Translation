"""Tutorial .scr tilemap edits: rewrite Japanese text with the ASCII tutorial font."""

from __future__ import annotations

import struct

TUTORIAL_FONT_GLYPHS: dict[str, int] = {
    "0": 22,
    "1": 24,
    "2": 26,
    "3": 28,
    "4": 30,
    "5": 86,
    "6": 88,
    "7": 90,
    "8": 92,
    "9": 94,
    "A": 278,
    "B": 280,
    "C": 282,
    "D": 284,
    "E": 286,
    "F": 342,
    "G": 344,
    "H": 346,
    "I": 348,
    "J": 350,
    "K": 406,
    "L": 408,
    "M": 410,
    "N": 412,
    "O": 414,
    "P": 470,
    "Q": 472,
    "R": 474,
    "S": 476,
    "T": 478,
    "U": 534,
    "V": 536,
    "W": 538,
    "X": 540,
    "Y": 542,
    "Z": 598,
    "(": 156,
    ")": 158,
    ",": 214,
    ".": 216,
    "-": 218,
    "!": 220,
    "?": 222,
}

# Each screen has 10 lines of 15 cells (16x16 glyphs) starting at tile row 4.
SCREEN_LINES: dict[str, list[str]] = {
    "tut_D00.scr": [
        "KAMEN RIDER",
        "BATTLE GAME!",
        "GANBARIDE!",
        "TEAM 2 RIDERS,",
        "BATTLE CPU OR",
        "YOUR FRIENDS!",
        "",
        "LET ME EXPLAIN",
        "THE BASIC",
        "CONTROLS NOW!",
    ],
    "tut_D01.scr": [
        "FIRST, LET US",
        "LEARN TO READ",
        "THE SCREEN.",
    ],
    "tut_D02.scr": [
        "THIS IS YOUR",
        "TEAM STAMINA.",
        "",
        "DROP RIVAL",
        "STAMINA TO 0",
        "TO WIN!",
        "",
        "IF YOUR TEAM",
        "HITS 0, YOU",
        "LOSE!",
    ],
    "tut_D03.scr": [
        "THIS IS THE",
        "SLOT!",
        "STOP 3 SLOTS,",
        "COMPARE TOTAL",
        "TO GO FIRST",
        "OR SECOND!",
        "",
        "THE NUMBERS",
        "ARE AP (ATTACK",
        "POINTS).",
    ],
    "tut_D04.scr": [
        "THIS IS THE",
        "RIDE POWER",
        "GAUGE.",
        "",
        "IT FILLS DURING",
        "THE BATTLE.",
        "",
        "AT 100 OR MORE,",
        "YOU CAN USE A",
        "FINISHER!",
    ],
    "tut_D10.scr": [
        "IN CARD SCAN,",
        "PICK 2 KAMEN",
        "RIDERS FOR THE",
        "BATTLE.",
        "",
        "YOUR HERO CARD",
        "CHOICE DECIDES",
        "TEAM STRENGTH.",
    ],
    "tut_D11.scr": [
        "THE 1ST SCANNED",
        "RIDER GOES IN",
        "FRONT. THE 2ND",
        "GOES IN REAR.",
        "",
        "FRONT RIDERS",
        "ATTACK THE FOE.",
        "REAR RIDERS",
        "GIVE SUPPORT!",
    ],
    "tut_D12.scr": [
        "NO CARD? PRESS",
        "START TO SKIP",
        "CARD SCAN.",
        "",
        "A REPLACEMENT",
        "RIDER WILL JOIN",
        "SO YOU CAN",
        "PLAY!",
    ],
    "tut_D20.scr": [
        "WHEN YOU FORM A",
        "TEAM, THE BELT",
        "LAMP ROULETTE",
        "STARTS BEFORE",
        "THE BATTLE!",
    ],
    "tut_D21.scr": [
        "ROULETTE START!",
        "TOUCH THE BELT",
        "BUTTON ON THE",
        "LOWER SCREEN OR",
        "PRESS B TO STOP",
        "THE ROULETTE!",
    ],
    "tut_D22.scr": [
        "WHEN YOU STOP",
        "THE ROULETTE,",
        "THE BELT BUTTON",
        "COLOR BOOSTS",
        "DIFFERENT STAT!",
    ],
    "tut_D30.scr": [
        "BATTLE STARTS",
        "WITH THE SLOT",
        "PHASE.",
    ],
    "tut_D31.scr": [
        "WHEN SLOTS SPIN",
        "TOUCH THE LOWER",
        "SCREEN BUTTON",
        "OR HIT X, Y, A",
        "TO STOP SLOTS.",
        "",
        "THE TEAM WITH",
        "MORE TOTAL AP",
        "GOES FIRST!",
    ],
    "tut_D32.scr": [
        "MATCH COLORED",
        "PANELS FOR A",
        "FIERCE ATTACK!",
        "",
        "FIERCE ATTACK",
        "STRIKES FIRST",
        "AND DEALS BIG",
        "DAMAGE!",
    ],
    "tut_D40.scr": [
        "FROM ROUND 2,",
        "CHOOSE A TACTIC",
        "IN TACTIC PHASE",
        "AT THE START",
        "OF EACH ROUND.",
    ],
    "tut_D41.scr": [
        "IN TACTIC PHASE",
        "TOUCH THE LOWER",
        "SCREEN BUTTON,",
        "OR HIT X, Y, A",
        "TO PICK THIS",
        "ROUND TACTIC.",
    ],
    "tut_D42.scr": [
        "THERE ARE 3",
        "TACTICS.",
        "FINISHER CAN BE",
        "CHOSEN WHEN THE",
        "RIDE POWER",
        "GAUGE IS 100 OR",
        "MORE!",
    ],
    "tut_D43.scr": [
        "SPECIAL SCAN",
        "READS A YELLOW",
        "SPECIAL CARD",
        "BARCODE. IT",
        "HELPS THE RIDER",
        "WITH COOL MOVES",
        "",
        "USE ONLY ONCE",
        "PER BATTLE.",
    ],
    "tut_D44.scr": [
        "MEMORY CHANGE",
        "IS SPECIAL FOR",
        "W IN FRONT!",
        "",
        "SCAN HERO CARD",
        "OF A DIFFERENT",
        "W FORM TO POWER",
        "UP!",
    ],
    "tut_D45.scr": [
        "DO NOTHING, AND",
        "THE SLOT PHASE",
        "STARTS AT ONCE.",
    ],
    "tut_D50.scr": [
        "PICK A FINISHER",
        "IN TACTIC PHASE",
        "AT ROUND START.",
        "YOUR TEAM USES",
        "IT ON ITS TURN!",
    ],
    "tut_D51.scr": [
        "WHEN A FINISHER",
        "RUNS, A MARK",
        "DROPS FROM THE",
        "TOP OF SCREEN.",
        "WHEN IT ALIGNS",
        "WITH THE MARK,",
        "HIT BELT BUTTON",
        "OR PRESS B!",
    ],
    "tut_D52.scr": [
        "TIME IT WELL TO",
        "BOOST FINISHER",
        "POWER!",
    ],
    "tut_D60.scr": [
        "WHEN ONE TEAM",
        "STAMINA HITS 0,",
        "BATTLE OVER!",
    ],
    "tut_D61.scr": [
        "TEAM STRENGTH",
        "DEPENDS ON HERO",
        "CARD STATS AND",
        "CARD COMBOS!",
    ],
    "tut_D62.scr": [
        "TRY MANY CARD",
        "COMBINATIONS TO",
        "BUILD YOUR OWN",
        "STRONGEST TEAM!",
    ],
}

SCREEN_COLS = 15
SCREEN_LINES_COUNT = 10
HEADER_SIZE = 32
BACKGROUND_ENTRIES = ((991, 990), (1023, 1022))


def _char_banks(line: str) -> list[int]:
    banks = [0] * len(line)
    start = 0
    while start < len(line):
        while start < len(line) and line[start] == " ":
            start += 1
        end = start
        while end < len(line) and line[end] != " ":
            end += 1
        token = line[start:end].strip(".,!?()")
        if any(ch.isdigit() for ch in token):
            for index in range(start, end):
                banks[index] = 2
        start = end
    return banks


def edit_tutorial_scr(data: bytes, member: str) -> bytes:
    lines = SCREEN_LINES[member]
    if len(lines) > SCREEN_LINES_COUNT:
        raise ValueError(f"{member} has too many lines")
    if len(data) < HEADER_SIZE + 1024 * 2:
        raise ValueError("scr file too small")
    entries = list(struct.unpack_from("<1024H", data, HEADER_SIZE))
    for line_index in range(SCREEN_LINES_COUNT):
        line = lines[line_index] if line_index < len(lines) else ""
        if len(line) > SCREEN_COLS:
            raise ValueError(f"{member} line {line_index} too long: {line!r}")
        banks = _char_banks(line)
        tile_y = 4 + line_index * 2
        for col in range(SCREEN_COLS):
            char = line[col] if col < len(line) else " "
            tile_x = 1 + col * 2
            if char == " ":
                top, bottom = BACKGROUND_ENTRIES
                entries[tile_y * 32 + tile_x] = top[0]
                entries[tile_y * 32 + tile_x + 1] = top[1]
                entries[(tile_y + 1) * 32 + tile_x] = bottom[0]
                entries[(tile_y + 1) * 32 + tile_x + 1] = bottom[1]
                continue
            glyph = TUTORIAL_FONT_GLYPHS.get(char)
            if glyph is None:
                raise ValueError(f"{member} unsupported char {char!r}")
            bank = banks[col] if col < len(banks) else 0
            flag = bank << 12
            entries[tile_y * 32 + tile_x] = glyph | flag
            entries[tile_y * 32 + tile_x + 1] = (glyph + 1) | flag
            entries[(tile_y + 1) * 32 + tile_x] = (glyph + 32) | flag
            entries[(tile_y + 1) * 32 + tile_x + 1] = (glyph + 33) | flag
    output = bytearray(data)
    struct.pack_into("<1024H", output, HEADER_SIZE, *entries)
    return bytes(output)
