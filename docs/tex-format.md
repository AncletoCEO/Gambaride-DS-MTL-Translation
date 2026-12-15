# `tex\0` texture format and UI graphics

Ganbaride menus, buttons and titles are **images**, not text: there is no menu string table in the
1,490 `.paz` files (6,528 members). They must be edited as textures.

## Header (40 bytes)

| Offset | Type | Meaning |
|--------|------|---------|
| `0x00` | 4 bytes | magic `tex\0` |
| `0x04` | u16/u16 | base / flags (2, 3 or 4) |
| `0x08` | u16 | format: `5` = palette first, `6` = palette last, `256` = `.char` asset |
| `0x0A` | u16 | secondary value (5, 3, 192, 256) |
| `0x0C` | u32 | header size (40) |
| `0x10` | u32 | width, or 8-pixel tiles |
| `0x14` | u32 | height, or 8-pixel tiles (`1` = height derived from pixel size) |
| `0x18` | u32 | end of the palette block |
| `0x1C` | u32 | pixel block size |
| `0x20` | u32 | reserved |
| `0x24` | u32 | reserved |

## Layout

- **Format 5** (menus): header → RGB555 palette → pixels.
- **Format 6** (`adv_font.tex` font atlas): header → pixels → palette.
- Pixels use a **linear raster** (not 8x8 tiles), 4 or 8 bpp.
- bpp is inferred from `pixel_size / (width * height)`; when `0x14 > 1`, width/height are 8-pixel
  tiles.

Verified:

| Asset | Dimensions | bpp | Layout |
|-------|------------|-----|--------|
| `ycard.paz/menu_card.tex` | 256x256 | 4 | palette first |
| `fk_gm_m2d1.paz/button3D.tex` | 256x128 | 8 | palette first |
| `fk_gm_m2d1.paz/info_back.tex` | 512x128 | 8 | palette first |
| `adv_cmn0.paz/adv_font.tex` | 256x256 | 8 | palette last |

The API lives in `tools/nds_translate/tex.py`:

- `parse(data)` → `TextureImage` (dimensions, bpp, palette, pixels, offsets).
- `replace_pixels(data, pixels)` → rewrites the pixel block with the same size.
- `save_png(...)` / `indices_from_image(...)` → visual editing (Pillow, development only).

## Verified assets and limitations

Decode correctly (visually confirmed): `menu_card.tex` (256x256 4bpp), `menu_card2.tex`,
`button3D.tex`, `info_back.tex` and `adv_font.tex`.

Pending:

- `mes_scan.tex` (33,320 bytes, header `fmt=5`, `pal_end=552`, `px=32768`): stored pixels do not
  decode as linear/tiled 4bpp 256x256 nor 8bpp 256x128; needs a separate layout/compression check.
- `menu_card2.tex`: 256x128 8bpp (two 128x128 halves); the Japanese labels inside are drawn
  with a tiny ~8px bitmap font that does not match `card_font.tex` cell metrics, so each label
  still needs localized coordinates plus the matching font before editing.
- Window assets with a small palette (`menu_cardwin.tex`, `mes_scanwin.tex`, `card_font.tex`): the
  geometry is inferred correctly but pixel indices exceed the declared palette (palette banks or a
  second color block still missing).
- `card_font.tex`: 4bpp linear 256x128, 4-colour palette stored first at offset 40 even though
  `fmt=6`, pixel data at offset 48. Glyph grid is 32 columns x 8 rows of 8x16 cells with a 2px
  top offset; row 2 cols 16-25 are `0-9`, row 6 cols 0-25 are `A-Z`. Exposed as `SmallFont` in
  `tools/nds_translate/font.py`.
- `.char` fonts (`key.char`, `vs_font.char`, `tut_font0.char`, `fonts_CHR.char`): 256x256 4bpp
  with 16x16 glyph cells laid out in a 16x16 grid (256 glyphs).
- `.char` (`fmt=256`): 4bpp, 8x8 tiled raster, palette first. Dimensions: `width = field_0x10 * 8`,
  `height = u16 @0x0A`; `parse()` untiles the pixels so the rest of the API stays linear, and
  `replace_pixels()` re-tiles on write. Verified on `key.char` (256x256 keyboard/font atlas with
  kana, ASCII upper/lowercase, digits and symbols).
- `.scr`: 32x32 tilemap (32-byte header + 1,024 u16 entries; 2,080 bytes). Entry bits: `0-9`
  tile index, `10` hflip, `11` vflip, `12-15` palette bank (16 colors per bank from the `.char`
  palette). `tools/nds_translate/scr.py` parses and renders it with the paired `.char`. Verified
  on `yttl0.paz/key_bg.scr` (keyboard background); `menu_back1.scr` still renders noisy with the
  current tileset pairing (needs its own `.char`/tile-base mapping).

Note: `menu_card.tex` is a **word atlas** (カード, へんしゅう, こうかん, せんたく, けってい, とろく,
はずす, …) that the game composes on screen. Translating it means redrawing each word cell.
