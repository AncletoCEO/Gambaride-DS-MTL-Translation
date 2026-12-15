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
| `ycard.paz/menu_card2.tex` | 256x256 | 4 | palette first (16 banks of 16 colours) |
| `ycard.paz/mes_scan.tex` | 256x256 | 4 | palette first (16 banks of 16 colours) |
| `ycard.paz/err_connect.tex` | 256x64 | 4 | palette first (16 banks of 16 colours) |
| `fk_gm_m2d1.paz/button3D.tex` | 256x256 | 4 | palette first (16 banks of 16 colours); 2 frames |
| `ycard.paz/mes_trade.tex` | 256x128 | 4 | palette first |
| `fk_gm_m2d1.paz/info_back.tex` | 512x128 | 8 | palette first |
| `adv_cmn0.paz/adv_font.tex` | 256x256 | 8 | palette last |

`parse()` already returns 4bpp for fmt 5 textures with `flags=3`, `tiles_w=32`,
`tiles_h=16`, a 512-byte palette and `pixel_size <= 32768`; `height` is derived as
`pixel_size * 2 / 256`. `parse_4bpp(data, width=...)` is available for explicit control.
`replace_pixels(data, pixels, image=texture)` writes back using a supplied `TextureImage`.

UI text is rendered with the game's own `fonts.NFTR` (`ds_font.paz`, 12x16 cells, 2bpp,
proportional ASCII including lowercase + Japanese, 392 glyphs). `tools/nds_translate/font.py`
exposes `NitroFont` / `load_nitro_font` and `stamp()`. `menu_edit.py` draws mixed-case English
with NFTR when it fits a region and falls back to a scaled Pillow bitmap font for tight boxes.

The API lives in `tools/nds_translate/tex.py`:

- `parse(data)` → `TextureImage` (dimensions, bpp, palette, pixels, offsets).
- `replace_pixels(data, pixels)` → rewrites the pixel block with the same size.
- `save_png(...)` / `indices_from_image(...)` → visual editing (Pillow, development only).

## Verified assets and limitations

- `menu_card2.tex`, `mes_scan.tex`, `button3D.tex` and `err_connect.tex` are 4bpp linear
  rasters with 16 palette banks of 16 colours. Their header `height` field describes one
  128-line frame while the pixel block holds the whole image; `parse()` now derives the
  height from `pixel_size * 2 / 256`.
- `button3D.tex` (both `fk_gm_m2d1/2.paz` copies) and `err_connect.tex` are fully translated
  (fixing the earlier 8bpp button3D patch): 4 bottom instruction lines and the two error
  messages, rendered with mixed-case English using `fonts.NFTR`.
- `menu_card2.tex`: all Japanese text is translated (`Card not owned`, `Owned`, `Your Cards`,
  `Rival's Cards`, both tips, and the packed `みる`/`とじる` labels as `View`/`Close`). The top
  half is digit/art sprites (no Japanese text).
- `select3D.tex` (`fk_gm_m2d.paz`, 4bpp 256x256): embossed `Freeride Mode` title (y40-54) and
  `Not enough GP!` message (y97-110) translated; background indices 0/1/2 are near-black so the
  flat clear is invisible.
- `mmenu_under0.tex` (`yttl1.paz`, **4bpp 256x512**, 16 palette banks, `pixel_size=65536`):
  `parse()` now decodes it as 4bpp (previously misread as 8bpp 256x256, which made the image
  look interlaced). `mmenu_under0.spr3d` provides 96 unique UV rects for the icons/text; all text
  fragments and the unreferenced sheet labels were translated in place (`edit_mmenu_under0`),
  and the `Ⓑ もどる` button became `BACK` keeping its icon/pill. `mmenu_under1.tex` has no text.
- `CF_scanUP01.tex` (`fk_cmpscan.paz`, 4bpp 256x256): stat labels `Stamina`, `Attack`, `Defense`,
  `Finisher`, `Minus`, the packed counter/time tokens `まい`/`あと`/`びょう` (rendered as
  `pcs`/`left`/`sec`) and the large title `Complete Scan Mode` are translated; digits and
  graphics are untouched.
- `freeride_cardgetBG.tex` (`fk_gm_m2d1/2.paz`, 8bpp 512x128, two 256x128 halves): logo
  `カードでくじ` replaced with a `CARD LOTTERY` badge on both halves by
  `edit_freeride_cardget_bg`; the ~4px microtext inside the card graphic is unreadable and kept
  as decorative art.
- `CF_text.tex` (8bpp 512x16) already contains English (`C:COMPLETE COMPLETE`), so it is not
  modified. `chXX_01.tex`/`chXX_02.tex` and `tut_U*.tex` are portrait/art textures with no text.
- `pictwatch.paz/photo_UP.char` is a 4bpp tiled 256x256 full-screen bitmap for
  `photo_rider.scr` (Model Viewer controls), not a tileset; `edit_photo_up_char()` clears the
  Japanese label boxes and redraws them with `fonts.NFTR` (`MODEL VIEWER`, `SWITCH MOTION`,
  `ROTATE`, `BACK`, `VIEW RIDER`, `ZOOM IN/OUT`, `SELECT UP/DOWN`, `MENU MODE CONTROLS VIEWER`).
- Other `.scr` without a matching `.char`: `story_scr*` are plain dialogue-box backgrounds,
  `blank.scr` is empty and `logo_scr.scr` renders Bandai/Natsume logos already in English.
  `ver_title.scr` displays `ver1..9_title.char` (8bpp tiled 256x192 full-screen cards); each card
  now gets an English title panel (`KAMEN RIDER BATTLE / GANBARIDE / CARD BATTLE WAR / VER. N`)
  via `edit_ver_title_char`, quantized to the card's 256-color palette.
- `spotname01.tex` (`adv_cmn0/1.paz`, 4bpp 256x256): packed atlas with stat labels, icons,
  `LEVEL UP`, place-name words, small venue labels (`GROUND`, `SCHOOL`, `SEA PARK`, `TOY`, `SHOP`,
  `AMUSEMENT PARK`) and a 12x12 kana glyph grid used by `.spr3d` records to compose names.
  `edit_spotname01` repaints all text rects, and `edit_spotname01_spr3d` resolves the overlapping
  composites: r26 reuses the existing `STN` rect (`POWER STN`), r15/r24 share the full 36px `OFFICE`
  rect with the blank r24 suffix moved after it, and r23 opens a 2px gap for `MIGHTY STN`.
  Multi-piece labels (`GROUND`, `SHOP`, `AMUSEMENT PARK`) are rendered as screen-coordinate strips
  and blitted into their texture pieces. The kana grid stays as the name-composition font; the two
  8px decorative sign lines at y=96 (r106/r109) remain as microtext. Repacking into the ~14%
  outside `.spr3d` rects is avoided because those zones contain unreferenced glyphs/digits.
- `story_map0.tex` (`ads_00..05.paz`, 4bpp 256x256): fully translated in `edit_story_map0`:
  all seven map text rows, direction labels, area names and the small white-box labels. The
  overlapping sprite rect `(76,140,15,12)` ('ショ' suffix of r047 `ジムショ`) is patched by
  `edit_story_map0_spr3d`: its quad in `story_map0.spr3d` is moved to the free atlas spot
  `(204,92)` and widened to 30x12 (`SHOP`), while r047 becomes `OFFICE` (PENGUIN OFFICE /
  POWER SHOP). The left words of rows 140/152/164 that existed only inside the large overlapping
  rects r029/r046 are edited directly as their own regions (`CENTER`, `LAB`, `POWER SUB`).
  `name_font_3d.tex` (`adv_cmn0.paz`) is a Japanese 3D name glyph atlas, not plain editable text.
- `mes_scan.tex`: decoded as 256x256 4bpp and translated using the UV rectangles from
  `mes_scan.spr3d` (51 unique rects; text fragments rewritten in place, graphics preserved).
- `.spr3d` sprite sheets (next to UI atlases): magic `spr\0`, `u32 count` at `0x0C`, header size
  `24` at `0x10`, metadata pointer at `0x14`, then `count` u32 record offsets starting at `0x18`
  (followed by a `0xFFFFFFFF` sentinel). Each record starts with `u32 quad_count, u32 data_ptr`
  (usually record+8); each quad is 20 bytes: `u16 flags_a, u16 flags_b, s16 x, s16 y, s16 w,
  s16 h, u16 u, u16 v, u16 tw, u16 th`. The source rectangle in the atlas is
  `(u, v, abs(w), abs(h))`, while `(x, y)` is the display offset. `tools/nds_translate/spr3d.py`
  exposes `parse_spr3d()` / `unique_rects()`; this gives exact fragment rectangles for
  `mes_scan.tex`, `mmenu_under0.tex`, `spotname01.tex`, `story_map0.tex`, `CF_scanUP01.tex`, etc.
- `menu_card.tex` (4bpp 256x256, `ycard.paz`) is fully translated: large labels and per-record
  headers (`CARD EDIT`, `CARD SELECT`, `CARD TRADE`, `CARD SEND`) use the 8x16 game font; the
  header suffix rects (240,0)/(240,16)/(240,32)/(240,48) are a 16+16+16+8 px sliced word
  rasterised as one 56px strip. The 12px small status labels are redrawn with `fonts.NFTR` using
  the rect's sampled text colour. The unreferenced Japanese strip at (165,172,61x12) is cleared;
  the bottom-left glyph rows (y216–250) are a font/icon strip, not labels, and stay untouched.
- `mes_trade.tex` (4bpp 256x128, `ycard.paz`) message atlas is fully translated with
  `fonts.NFTR`. Several sprite rects are nested prefixes/suffixes (e.g. `(0,80,48/80/112)` or
  `(60,96,12/44/88)`), so the English strings share those physical prefixes (`Faves:`,
  `card delet` + `ed?`/`ed!`). `edit_mes_trade_spr3d()` patches the `x` field of the text quads in
  `mes_trade.spr3d` (same 20-byte quad layout as `.spr3d`, x at +4) to center each record's
  English message and close the gaps left by shorter English text.
- Window assets with a small palette (`menu_cardwin.tex`, `mes_scanwin.tex`, `card_font.tex`): the
  geometry is inferred correctly but pixel indices exceed the declared palette (palette banks or a
  second color block still missing).
- `card_font.tex`: 4bpp linear 256x128, 4-colour palette stored first at offset 40 even though
  `fmt=6`, pixel data at offset 48. Glyph grid is 32 columns x 8 rows of 8x16 cells with a 2px
  top offset; row 2 cols 16-25 are `0-9`, row 6 cols 0-25 are `A-Z`. It is a full Japanese
  kana/kanji atlas (256 cells); exposed as `SmallFont` in `tools/nds_translate/font.py`.
- Name-entry keyboard (`yttl0.paz`): `key_bg.scr` + `key_bg.char` are a plain panel background;
  `key_blank.scr` maps the keyboard character grid from `key_blank.char` / `key.char` (4bpp tiled
  256x256, 16x16 glyph cells). `edit_keyboard_char` translates the command row (`SMALL`, `CONFIRM`,
  `BACK`, `NEXT`) in both atlases preserving the 7-step antialias ramp (gray or blue palette); the
  kana/ASCII rows stay as the input character layout.
- `name_font_3d.tex` / `name_font_2d.char` (`adv_cmn0/1.paz`): identical 4bpp 256x256 16x16-glyph
  name font atlases (kana + ASCII uppercase/lowercase); `name_font.bin` holds glyph metrics. They
  are font atlases, not plain editable labels, and already contain the full ASCII set.
- `.char` fonts (`key.char`, `vs_font.char`, `tut_font0.char`, `fonts_CHR.char`): 4bpp tiled
  atlases; `tut_font0.char` (256x256) stores 16x16 glyph cells as 3 strips of 5 columns x 16 rows
  (hiragana, katakana, ASCII digits/uppercase/punctuation).
- `.char` (`fmt=256`, tiled 8x8): `parse()` now supports both variants. `flags=3` assets are
  **4bpp tiled** (`width = field_0x10 * 8`, `height = field_0x0A`, e.g. `key.char` 256x256,
  `photo_bg.char` 256x128); `flags=4` assets are **8bpp tiled** (`width = pixel_size / height`,
  `height = field_0x0A`, e.g. `mmenu_upper0.char` 256x256, `menu_back1.char` 256x192). The
  earlier 4bpp-only decode made 8bpp `.scr` screens render as noise. `_untile8`/`_tile8` handle
  the 8bpp tiling and `replace_pixels()` re-tiles 8bpp CHR assets.
- `.scr`: 32x32 tilemap (32-byte header + 1,024 u16 entries; 2,080 bytes). Entry bits: `0-9`
  tile index, `10` hflip, `11` vflip, `12-15` palette bank (16 colors per bank from the `.char`
  palette). Verified on `menu_back1.scr`, `mmenu_upper0.scr` (backgrounds) and the tutorial
  screens. Tutorial archives use `tut_font0.char` as tileset: glyphs are 16x16 cells built from
  a 2x2 block of 8x8 tiles; the atlas has 3 strips of 5 columns (hiragana, katakana, ASCII
  digits/uppercase/punctuation). `tutorial_edit.py` rewrites the 10 lines x 15 cells text area
  using the ASCII glyph indices (spaces use background tiles 991/990/1023/1022).

Note: `menu_card.tex` is a **word atlas** (カード, へんしゅう, こうかん, せんたく, けってい, とろく,
はずす, …) that the game composes on screen. Translating it means redrawing each word cell.
`menu_card2.tex` and `mes_scan.tex` are also packed UI/text atlases, not single full-screen images.
