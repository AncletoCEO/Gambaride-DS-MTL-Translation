# Texture patch byte report

Generated from `data/ganbaride/texture-patches.json` (schema 1).

- Patches: **263** member patches across the supported archives.
- Changed bytes: **902,198**.
- ROM rebuild: **0 missing / 0 overflows / 0 non-ASCII**; all **263/263** texture patches
  verified applied in the rebuilt ROM; text coverage remains 100% (13,652 unique / 50,420 copies).
- Final ROM SHA-1: `708a42e5b988e5167ac16397ea3eff723f05a67c`.
- Output: `out/ganbaride-full/ganbaride.en.nds` (134,217,728 bytes).

## Per-member breakdown

| Member(s) | Patches | Changed bytes |
|---|---:|---:|
| `ent_*_NL.tex` | 82 | 312,016 |
| `ver*_title.char` | 9 | 237,362 |
| `stt_*_bst.tex` | 80 | 59,210 |
| `story_map0.tex + .spr3d` | 12 | 46,866 |
| `story_scr0.char` | 3 | 24,909 |
| `mes_scan.tex` | 1 | 21,624 |
| `freeride_cardgetBG.tex` | 2 | 21,854 |
| `mmenu_under0.tex` | 1 | 20,501 |
| `spotname01.tex + .spr3d` | 5 | 19,401 |
| `tut_D*.scr` | 26 | 17,756 |
| `menu_card.tex` | 1 | 12,902 |
| `button3D.tex` | 2 | 11,526 |
| `story_spr0.char` | 3 | 10,668 |
| `select2D.char` | 1 | 8,560 |
| `mes_trade.tex + .spr3d` | 2 | 7,473 |
| `menu_card2.tex` | 1 | 7,172 |
| `strategy.char` | 1 | 5,930 |
| `adv_font.bin + adv_font.tex` | 4 | 20,546 |
| `story_scr4..9.scr + story_scr11.scr` | 8 | 4,598 |
| `photo_UP.char` | 1 | 4,337 |
| `new_ver.tex` | 1 | 3,411 |
| `vs2p_info0.char` | 1 | 3,380 |
| `backup.tex` | 1 | 3,127 |
| `CF_scanUP01.tex` | 1 | 2,841 |
| `key.char + key_blank.char` | 3 | 2,604 |
| `card_tradewin.tex` | 1 | 2,012 |
| `photoview.tex` | 1 | 1,632 |
| `err_connect.tex` | 1 | 1,645 |
| `select3D.tex` | 1 | 1,401 |
| `CF_scan01.char` | 1 | 1,358 |
| `menu_lump.char` | 1 | 1,316 |
| `vs_font.char` | 1 | 1,001 |
| `title_under1.char` | 1 | 683 |
| `sc040_09_00.tex` | 1 | 179 |
| `sc040_09_02.tex` | 1 | 163 |
| `story_photo0.tex` | 1 | 234 |
| **Total** | **263** | **902,198** |

## Highlights of this pass

- **Pipeline**: `translate.py` now processes the union of `file_id`s from `patches.json` and
  `texture-patches.json`, including the 176 texture-only `.paz` archives; the final rebuild
  reports `Texture patches applied: 263/263`.
- **Real NDS geometry**: `tex.py` decodes width/height from the real exponent fields, handles
  flags `1` (8-bit 5-bit index + 3-bit alpha), `2` (2bpp LSB-first), `3` (4bpp), `4` (8bpp), `6`
  (8-bit 3-bit index + 5-bit alpha), preserves `.char` and legacy `adv_font`/`card_font` layouts,
  and exposes `set_texel`/`alpha_at` for A3I5/A5I3 assets.
- **Fixed geometry regressions**: `stt_*_bst.tex` is redrawn at 128x32 4bpp without mapping ink
  to transparent palette index 0; `ttl_logo0.tex` is intentionally left as the original title logo;
  `freeride_cardgetBG.tex` is redrawn at 256x256 8bpp as `CARD OUTLET`.
- **Menu contrast**: translated menu labels use a dark 1px outline (palette-limited dark index)
  around their bright glyphs so white text remains legible over light backgrounds.
- **P1 regressions and review fixes**: rider labels `DEN04`/`ZER01`; `title_under1` → `TOUCH TO START!`;
  story help screens anchored in the lower half with baseline-aligned punctuation and corrected
  `story_scr11`/`story_spr0` text; `strategy`, `story_photo0`, `CF_scanUP01`, `spotname01`,
  `story_map0`, `ver*_title`, `menu_card`, `menu_card2`, `mes_scan`, `button3D`, `select3D`,
  `mmenu_under0` and `tut_D00..04` corrected against the real `.spr3d`/`.spr2d`/`.nsbmd` layouts.
  Protected OAM cells are preserved (select2D digits, menu_card attribute icons, photoview icon,
  story_spr0 split sprites, button3D neighbour boxes), shared Japanese suffixes are cleaned, and
  the duplicated `BUTTON3D_LINES` / `_nitro_ink_width` definitions remain removed.
- **New P1 screens/HUD**: `select2D.char`, `CF_scan01.char`, `photoview.tex`, `new_ver.tex`,
  `sc040_09_00.tex` (`TEAM HP`), `sc040_09_02.tex` (`RIDE PWR +`) and `card_tradewin.tex` (A3I5)
  are translated in place within their real UV rectangles.
- **Validation**: before/after PNG previews for all 252 unique patched textures/screens plus
  alpha-aware and composed `.spr3d`/`.spr2d` record renders are in `out/validation/`
  (`*_before.png`, `*_after.png`, `*_compare.png`), decoded with the real NDS dimensions.

## Intentionally unchanged UI / later phases

- Phase C (P2) dynamic card/skill banners remain a follow-up change: `ent_*.paz/SKL_*.tex`,
  `CAD_*.paz/*_HCN.tex` + `pictwatch.paz/*_HCN.tex`, `CAD_*_FAR*.tex`, `RSK_*.tex`,
  `SPD_*_SUB.tex`, optional lower half of `sp_*.tex`, and optional `staff_roll.paz/sr_font1..3.char`.
- `key_bg.scr` / `key_bg.char`, `menu_back0/1.scr`, `title_under0.scr`, `info_back.tex`,
  `card_back2.tex`, window textures (`menu_cardwin.tex`, `mes_scanwin.tex`, `CF_window.tex`) and
  barcode/logo assets contain no Japanese label text.
- `name_font_3d.tex` / `name_font_2d.char` and `card_font.tex` are font/name atlases.
- The 12x12 kana grid in `spotname01.tex`, the kana rows in `key.char`/`key_blank.char`, the
  tiny legal microtext below `title_under1.char` and the ~6–8px printing inside the photographed
  card slot of `freeride_cardgetBG.tex` remain art/legal data.
- `yttl2.paz` publisher logos remain brand art; `yttl1.paz/ttl_logo0.tex` keeps the original
  Japanese title logo by user preference.
- `fk_gm_*` 3D mode textures (`GM00/GM01`) are small poster/prop artwork; `dm_dan*` `newVer*.tex`
  are 64x64 8bpp stylized logo art over key art and are left unchanged.
