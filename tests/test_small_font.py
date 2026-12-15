from tools.nds_translate.font import SMALL_DIGIT_INDEX, SMALL_UPPER_INDEX, SmallFont
from tools.nds_translate.tex import TextureImage


def _font():
    pixels = bytearray(256 * 128 // 2)
    for y in range(8):
        pixels[y * 128] = 0x11
    atlas = TextureImage(
        width=256,
        height=128,
        bpp=4,
        palette=((0, 0, 0), (255, 255, 255), (255, 255, 255), (255, 255, 255)),
        pixels=bytes(pixels),
        pixel_offset=48,
        palette_offset=40,
        palette_size=8,
        palette_last=False,
    )
    return SmallFont(atlas=atlas)


def test_small_font_ascii_indices():
    assert SMALL_DIGIT_INDEX == 80
    assert SMALL_UPPER_INDEX == 192


def test_small_font_glyphs_exist():
    font = _font()
    for char in "AZ09":
        glyph = font.glyph(char)
        assert glyph is not None
        assert len(glyph) == 16 and len(glyph[0]) == 8
    assert font.glyph("a") is None
