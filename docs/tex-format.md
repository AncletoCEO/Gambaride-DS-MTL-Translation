# `tex\0` texture format and UI graphics

Ganbaride menus, buttons and titles are **images**, not text: there is no menu string table in the
`.paz` files. They are edited as textures and written back as byte-diff patches.

## Header (40 bytes)

| Offset | Type | Meaning |
|--------|------|---------|
| `0x00` | 4 bytes | magic `tex\0` |
| `0x04` | u16 | base |
| `0x06` | u16 `flags` | NDS texture format: `1` = 8-bit texel with 5-bit palette index + 3-bit alpha, `2` = 2bpp (4-colour, LSB-first), `3` = 4bpp (16-colour), `4` = 8bpp (256-colour), `5` = TEX4x4 compressed, `6` = 8-bit texel with 3-bit palette index + 5-bit alpha (8-colour palette) |
| `0x08` | u16 `fmt` | width exponent `S = log2(width) - 3` → `width = 8 << fmt`; `256` = tiled `.char` asset; `6` = legacy `adv_font` / `card_font` exception |
| `0x0A` | u16 `fmt2` | height exponent `T = log2(height) - 3` → `height = 8 << fmt2`; for `.char` (`fmt=256`) this is the literal height in pixels |
| `0x0C` | u32 | header size (40) |
| `0x10` | u32 | palette block size in bytes (for `.char`: width in 8px tiles) |
| `0x14` | u32 | palette bank count (for `.char`: height in 8px tiles) |
| `0x18` | u32 | end of palette block (`40 + palette_size`) |
| `0x1C` | u32 | pixel block size in bytes |
| `0x20` | u32 | reserved |
| `0x24` | u32 | reserved |

## Layout

- Non-`.char` pixels are a **linear raster**, 2, 4 or 8 bpp. `.char` (`fmt=256`) pixels are **8x8
  tiled** (`flags=3` = 4bpp, `flags=4` = 8bpp).
- Palette is RGB555 little endian at offset 40. The legacy `fmt=6` exception applies to:
  - `adv_font.tex` (flags=3): **4bpp 512x256**, **palette first** (256-entry/16-bank
    palette at offset 40, pixels at `palette_end` 552). It is a 32-column x 16-row grid of
    **16x16 glyphs**; each nibble is a shade index (0 background, dark outline/edge and
    bright fill layers, 16 colour banks selected by the dialogue renderer).
  - `card_font.tex` (flags=2): 256x128 4bpp, **palette first** (8-byte 4-colour palette at
    offset 40, pixels at offset 48).
- The real NDS dimensions are used whenever `width * height * bits / 8 == pixel_size`. A legacy
  fallback remains for historical synthetic test headers; `parse_4bpp(data, width=...)` is kept
  for backward compatibility.
- A3I5/A5I3 textures expose `TextureImage.index_at()`, `alpha_at()` and the helper
  `set_texel(pixels, image, x, y, index, alpha)`; `set_index()` preserves alpha bits.
- `replace_pixels(data, pixels, image=texture)` re-tiles `.char` or rewrites the linear raster.
- `save_png(...)` and `indices_from_image(...)` are development-only Pillow helpers.

### Verified dimensions

| Asset | Dimensions | Format | Layout |
|-------|------------|--------|--------|
| `ycard.paz/menu_card.tex` | 256x256 | 4bpp | linear, palette first |
| `ycard.paz/menu_card2.tex` | 256x256 | 4bpp | linear, palette first (16 banks) |
| `ycard.paz/mes_scan.tex` | 256x256 | 4bpp | linear, palette first |
| `ycard.paz/mes_trade.tex` | 256x128 | 4bpp | linear, palette first |
| `ycard.paz/err_connect.tex` | 256x64 | 4bpp | linear, palette first |
| `ycard.paz/card_tradewin.tex` | 128x256 | 8-bit 5-bit index + 3-bit alpha | linear, palette first |
| `ycard.paz/card_font.tex` | 256x128 | 4bpp | legacy `fmt=6`, palette first |
| `fk_gm_m2d1/2.paz/button3D.tex` | 256x256 | 4bpp | linear, palette first (16 banks) |
| `fk_gm_m2d.paz/select3D.tex` | 256x256 | 4bpp | linear, palette first |
| `fk_gm_m2d.paz/select2D.char` | 256x256 | 4bpp | tiled `.char`, palette first |
| `fk_cmpscan.paz/CF_scan01.char` | 256x256 | 4bpp | tiled `.char`, palette first |
| `fk_cmpscan.paz/CF_scanUP01.tex` | 256x256 | 4bpp | linear, palette banks |
| `pictwatch.paz/photoview.tex` | 256x256 | 4bpp | linear, palette first |
| `yttl1.paz/mmenu_under0.tex` | 256x512 | 4bpp | linear, palette first (16 banks) |
| `yttl1.paz/title_under1.char` | 256x256 | 4bpp | tiled `.char`, palette first |
| `yttl1.paz/ttl_logo0.tex` | 256x128 | 8bpp | linear, palette first |
| `yttl1.paz/story_spr0.char` | 256x256 | 4bpp | tiled `.char`, palette first |
| `adv_cmn0.paz/adv_font.tex` | 512x256 | 4bpp | legacy `fmt=6`, palette first (16 banks, 16x16 glyph cells) |
| `adv_cmn0.paz/story_scr0.char` | 256x256 | 4bpp | tiled `.char`, palette first |
| `dm_eff_demo_new.paz/new_ver.tex` | 256x64 | 4bpp | linear, palette first |
| `btl_MAIN.paz/sc040_09_00.tex` | 128x64 | 4bpp | linear, palette first |
| `btl_MAIN.paz/sc040_09_02.tex` | 256x32 | 4bpp | linear, palette first |
| `fk_gm_m2d1/2.paz/freeride_cardgetBG.tex` | 256x256 | 8bpp | linear, palette first |
| `stt_*.paz/*_bst.tex` | 128x32 | 4bpp | linear, palette first |
| `ent_*.paz/*_NL.tex` | 256x64 | 4bpp | linear, palette first |
| `yttl0.paz/name_font.tex` | 256x256 | 2bpp | linear, LSB-first, palette first |

`parse()` returns the real NDS dimensions (for example `ttl_logo0.tex` is a single 256x128 8bpp
image, `freeride_cardgetBG.tex` is 256x256, `stt_*_bst.tex` is 128x32, and
`card_tradewin.tex` is 128x256 A3I5).

## Text rendering

UI text is rendered with the game's own `fonts.NFTR` (`ds_font.paz`, 12x16 cells, proportional
ASCII including lowercase + Japanese). `tools/nds_translate/font.py` exposes `NitroFont` /
`load_nitro_font` / `stamp()`. `menu_edit.py` draws mixed-case English with NFTR when it fits and
falls back to a scaled Pillow bitmap font for tight boxes. `edit_story_scr0_char` builds ASCII
glyphs from the same font into unused cells of `story_scr0.char` (palette bank 8 and shadow index
11), leaving background tiles untouched.

## Translated UI assets and implementation notes

- `ycard.paz/menu_card.tex`: word/label atlas redrawn in place. Headers, large labels, small
  labels, `SORT`/`BINDER` (y216), `BACK` (y228), separated `SWAP`/`DEL`, `ALL`/`CARDS` inside the
  OAM cells `(0,96,20,16)` / `(32,96,40,16)`, `SPEC` at `(100,100,36,12)`, and the attribute icon
  cells at `x=72..99, y=96..111` preserved intact; the clear strip starts at `x=157` to remove the
  one-pixel remnant at `x=163`. The sliced header uses the four suffix rects
  `(240,0/16/32/48)` as one strip.
- `ycard.paz/menu_card2.tex`: all right-column labels (`FINISHER`, `MOVE`, `VIEW` replacing red
  `ミル`, `RIDER`, `SKILL`, `ATTACK`, `DEFENSE`, `STAMINA`, `REAR`, `RARITY`, `TYPE`, `EFFECT`),
  the middle block (`CARD`, `NOT OWNED`, `OWNED`, `SPECIAL`, `CARD`/`INFO`, `YES`, `NO`,
  `YOUR CARDS`, `RIVAL CARDS`), the two tips, `SEC`, and the separated `VIEW` (inside
  `160..192`) / `CLOSE` buttons are translated. `CLOSE` keeps the original blue button frame and
  replaces only the square icon/text interior; the shared Japanese text strip at `x=155..207` is
  completely cleared before repainting.
- `ycard.paz/mes_scan.tex`: translated from `mes_scan.spr3d` UV rects; the duplicate
  `(112,32,128)` / `(112,32,112)` rect was unified, the shared `KAMEN RIDER W` / `W'S` crop is
  redrawn once, residue rects `(232,16,24,16)` (`ダブル`) and `(240,32,16,24)` (`]`) are cleared,
  and all fragment boxes have horizontal padding to avoid the old
  `NOW!MODE` / `MISMATCH!MEMORY` / `JOKERFIGHT!` collisions.
- `ycard.paz/mes_trade.tex` + `.spr3d`: fully translated atlas using NFTR; `edit_mes_trade_spr3d`
  centers the English message quads and closes gaps left by shorter text.
- `ycard.paz/err_connect.tex`: two connection error lines redrawn with NFTR.
- `ycard.paz/card_tradewin.tex`: A3I5 128x256 trade-window atlas; the three Japanese lines at
  `(32,192/208/224)` are cleared to transparent across the full 96px atlas width (x=32..127,
  including the old `ード`/`ド` remnants outside the 80px/64px quads) and redrawn within the
  original 80px/64px widths as white opaque texels with the original dark shadow (index 1,
  alpha 6): `CARD NOT OWNED`, `RIVAL CARDS`, `YOUR CARDS`, preserving the window frame and
  vertical `TRADE CARD` label.
- `fk_gm_m2d1/2.paz/button3D.tex`: both copies translated; the missing binder line
  (`CARD ADDED TO` / `BINDER!` clipped to `(192,144,40,16)` while preserving `x=232..239`) is
  redrawn, `Normal` fits strictly in `x=70..110` (`Hard` occupies `0..68`), and the stale slash
  is cleared. `select3D.tex` has `Freeride Mode` and `Not enough GP!` with a wider clear box that
  removes the old trailing `!`.
- `fk_gm_m2d.paz/select2D.char`: set-selector atlas; `B BACK` composed from the five rec0 button
  pieces, `IS SET`, `SET 1..9` (clear 64x32 boxes with inner padding), the `B`/`CARD` and
  `GAME BATTLE IS SET 9!` strips in the five 8px OAM rects, and `COMING SOON` in the rec39 strip
  are redrawn in English while preserving the nine 16x16 digit cells at `x=112..247, y=192`.
- `fk_cmpscan.paz/CF_scan01.char`: `SLIDE TO` / `SCAN CARD!` redrawn over the cleared text zone.
- `pictwatch.paz/photoview.tex`: `VIEW` / `BACK` / `SLIDESHOW` inside the exact rec0 quads
  `(32,32,24,16)`, `(56,32,32,16)` and `(88,32,64,16)`, preserving the purple circular icon at
  `(152,32,16,16)`, plus `CAN'T VIEW YET` and the bottom `B BACK` pill translated in place.
- `dm_eff_demo_new.paz/new_ver.tex`: `GANBARIDE`, `NOW RUNNING` and `SET` (split across the two
  28x12 atlas halves that compose the kanji `第` on screen) replace the Japanese banner text; the
  furigana and tiny kanji fragments are cleared.
- `btl_MAIN.paz/sc040_09_00.tex` (`TEAM HP`) and `sc040_09_02.tex` (`RIDE PWR +`) fit their real
  `48x8` HUD UV rectangles (`U=[0..48], V=[56..64]` for `shp[23]`, and `x=168..216, y=16..24` for
  the ride gauge) in the HUD colour indices (magenta / cyan with dark shadow), avoiding clipping
  and keeping vertical clearance from the bars/digits.
- `fk_gm_m2d1/2.paz/freeride_cardgetBG.tex`: redrawn on a single 256x256 8bpp canvas as
  `CARD OUTLET`; the residual tilted oval border below the badge (`x=116..220, y=54..74`) is
  rebuilt from the surrounding horizontal gradient before drawing. The small ~6–8px printing
  inside the photographed card slot remains decorative art.
- `yttl1.paz/mmenu_under0.tex`: all packed menu labels are redrawn with inner padding to prevent
  collisions; `(0,480)`/`(0,272)` now compose `CARRY OVER` + `CARDS?`, `(128,416,120)` reads
  `GP INCREASED` while preserving the shared `!` cell `(248,416,8,16)` referenced by rec12/79,
  and all labels remain inside their quads.
- `yttl1.paz/title_under1.char`: subtitle becomes `TOUCH TO START!`; `yttl1.paz/ttl_logo0.tex`
  is intentionally left untouched as the original Japanese title logo by user preference.
  Tiny legal microtext below the subtitle is left untouched as copyright fine print.
- `yttl1.paz`, `adv_cmn0/1.paz` story screens: `story_scr4..9.scr` text is anchored in the lower
  half (rows 12–21, pitch 2) and punctuation uses the NFTR baseline instead of per-glyph vertical
  centering; `story_scr11.scr` is rewritten with `SCAN HEAD AND / TORSO LARGE / AND CLEARLY!` and
  red emphasis, plus the other scan instructions. `story_spr0.char` has `CALENDAR` / `CARD` in
  their two atlas regions (x=0..80 and x=80..144), `SET` drawn within its 24px left sprite pair
  while the right `ダン` sprite pair `(216,0,24,16)` is cleared, plus `STAMINA`, `ATTACK`,
  `DEFENSE`, `FINISHER`, `ALL`, `WEEK` and `LIGHT`.
- `story_map0.tex` + `.spr3d` (all six copies): labels corrected (`HALL`, `TOURNEY HQ`,
  `TOY SHOP`, `GROUND`, `AMUSEMENT`, `DELICIOSSO`, `SHRINE`, `SAIKYO STN`, `RESIDENTIAL`,
  `BAYSIDE`, `DATA SAVED!`, `NEXT`, `END`, etc.) with padding to avoid adjacent word collisions;
  `(204,92,30,12)` now carries `PLANT` for the relocated `POWER PLANT` suffix, `(64,116,20,12)`
  carries `NORTH`, and `PARK`, `SENSEI`, `LAWYER`, `JONAN`, `BIG ARENA`, `RESIDENTIAL` and
  `SUBURBS` replace the previous mistranslations.
- `spotname01.tex` + `.spr3d`: corrected labels (`HALL`, `SHOPPING`, `SHRINE`, `SAIKYO`,
  `DELICIOSSO`, `SENSEI`, `LAWYER`, `JONAN`, `BIG ARENA`, `STN`, `KONOMI`), the long
  `y=92..103, x=0..120` form name rendered as `CYCLONE JOKER` / `XTREME RISING`, and the 12x12
  cell words `LIGHT`, `NEW`, `RYUKI` painted across their referenced glyph cells. The shared kana
  suffix cells (`ご`, `う`) and duplicate `ト` subrect are hidden in the `.spr3d` records 89/92/93
  and 109 instead of repainting the shared kana grid; all rects have inner padding.
- `tools/nds_translate/fontpatch.py`: `adv_font.bin`/`.tex` patches add the `U+3000` space and
  full-width lowercase `ａ`–`ｚ` using 16x16 4bpp glyphs from
  `tools/nds_translate/lowercase_glyphs.py` (curated NFTR-derived masks + 4-connected
  `shade_clean` outline `1` / fill `15`); 85 printable ASCII codes are also mapped to
  little-endian `[ascii, 0x00]` table entries in free verified kanji slots. The older
  8bpp/palette-last write path corrupted the font atlas; the Pillow fallback and 8-connected
  NFTR outline produced ambiguous letters (`i`/`I`, `s`/`8`). Eight additional unused kanji
  slots are recycled
  for punctuation missing from the original table (`’`, `：`, `；`, `％`, `＠`, `＃`, `＝`, `～`),
  with matching `textfmt`/`translate.py` mappings so apostrophes, colons, percent signs, tildes and
  quotes survive page translation and encoding.
- `keychar`/`key_blank.char` command rows (`SMALL`, `CONFIRM`, `BACK`, `NEXT`) keep the 7-step
  antialias ramp; `photo_UP.char` Model Viewer controls, `strategy.char` (including removal of
  the residual red `!` at `(64,152,16,24)` under `NOW!`), `vs_font.char`, `menu_lump.char`,
  `vs2p_info0.char`, `backup.tex`, `story_photo0.tex` (`SEND`) and the version title cards
  (`ver1..9_title.char`, centered panel x20..236) are translated in place.
- `story_spr0.char` (three copies), `story_scr0.char` (three copies), `ver*_title.char`,
  `ent_*_NL.tex` (82 files) and `stt_*_bst.tex` (80 files) are all redrawn in place. Rider name
  labels now avoid mapping white ink to palette index 0 on `ACC00_bst`/`ACC01_bst` and are
  decoded at their real 128x32 4bpp geometry.
- `card_font.tex`: fixed 4bpp 256x128 legacy layout with a 4-colour palette at offset 40 and
  pixels at offset 48; glyph grid 32 columns x 8 rows of 8x16 cells, exposed as `SmallFont`.
- `.char` (`fmt=256`): `_untile4` / `_untile8` and `_tile4` / `_tile8` handle 4bpp and 8bpp tiled
  assets; `name_font.tex` (flags=2) is decoded as 256x256 2bpp LSB-first.
- `.scr`: 32x32 tilemap (32-byte header + 1,024 u16 entries; 2,080 bytes). Entry bits `0-9` tile
  index, `10` hflip, `11` vflip, `12-15` palette bank. Tutorial archives use `tut_font0.char`;
  `tut_D*.scr` screens are rewritten by `tutorial_edit.py` (`tut_D00..04` compacted to 9 lines).
- `tools/nds_translate/tex.py` `to_image()`/`save_png()` now return/emit RGBA for A3I5/A5I3
  formats so alpha is visible; `parse_4bpp()` derives width from `8 << fmt` for non-legacy
  layouts and 4bpp packing uses `position & 1`.

## Remaining work / non-editable art

- Phase C (P2) dynamic card/skill banners are still untranslated: `ent_*.paz/SKL_*.tex` (455),
  `CAD_*.paz/*_HCN.tex` + `pictwatch.paz/*_HCN.tex`, `CAD_*_FAR*.tex`, `RSK_*.tex`,
  `SPD_*_SUB.tex`, optional lower half of `sp_*.tex`, and optional `staff_roll.paz/sr_font1..3.char`.
- `yttl2.paz` publisher logos, `fk_gm_*` poster/prop art (`GM00/GM01`), `dm_dan*` `newVer*.tex`
  stylized logo art, printed card art (`CAD_*.paz/CAD_*.tex`, `title_card.tex`) and the 12x12 kana
  grid in `spotname01.tex` / keyboard atlases remain art/font data. Manual emulator visual pass is
  tracked in `aspec/changes/ganbaride-missing-ui-text/tasks.md`.

## Validation workflow

```powershell
python -m tools.nds_translate ganbaride-menu-build "<rom>.nds" --out data/ganbaride/texture-patches.json
python translate.py "<rom>.nds" --out out/ganbaride-full/ganbaride.en.nds --strict
python -m pytest tests/
```

`translate.py` processes the union of `file_id`s from `data/ganbaride/patches.json` and
`data/ganbaride/texture-patches.json` (including texture-only `.paz` archives) and prints
`Texture patches applied: X/Y`. The final rebuilt ROM has SHA-1
`708a42e5b988e5167ac16397ea3eff723f05a67c`, with 263/263 texture patches applied, 0 missing,
0 overflows and 0 non-ASCII strings.
