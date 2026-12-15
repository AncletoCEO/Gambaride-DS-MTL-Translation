import struct

from tools.nds_translate.tutorial_edit import (
    SCREEN_LINES,
    TUTORIAL_FONT_GLYPHS,
    edit_tutorial_scr,
)


def test_tutorial_translations_fit_screen():
    assert len(SCREEN_LINES) == 26
    for member, lines in SCREEN_LINES.items():
        assert 1 <= len(lines) <= 10, member
        for line in lines:
            assert len(line) <= 15, (member, line)
            for char in line:
                assert char == " " or char in TUTORIAL_FONT_GLYPHS, (member, char)


def test_edit_tutorial_scr_rewrites_text_rows():
    data = bytes(32) + bytes(1024 * 2)
    edited = edit_tutorial_scr(data, "tut_D01.scr")
    entries = struct.unpack_from("<1024H", edited, 32)

    # "FIRST, LET US": F = T342, comma = T214, space uses background tiles.
    assert entries[4 * 32 + 1] == 342
    assert entries[4 * 32 + 2] == 343
    assert entries[5 * 32 + 1] == 374
    assert entries[5 * 32 + 2] == 375
    assert entries[4 * 32 + 1 + 2 * 5] == 214
    assert entries[4 * 32 + 1 + 2 * 6] == 991
    assert entries[4 * 32 + 2 + 2 * 6] == 990
    assert entries[5 * 32 + 1 + 2 * 6] == 1023
    assert entries[5 * 32 + 2 + 2 * 6] == 1022
    # Header and rows outside the text area are preserved.
    assert edited[:32] == data[:32]
    assert entries[0] == 0
    assert entries[23 * 32] == 0
