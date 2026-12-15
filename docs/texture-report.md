# Texture patch byte report

Generated from `data/ganbaride/texture-patches.json` (schema 1).

- Patches: **73** member patches across the supported archives.
- Changed bytes: **428,076**.
- ROM rebuild: **0 missing / 0 overflows**; text coverage remains 100% (13,652 unique /
  50,420 copies).

## Textures and sprite tables

| Member | Copies | Changed bytes | Notes |
|---|---:|---:|---|
| `menu_card.tex` | 1 | 11,980 | word atlas, headers and small labels |
| `menu_card2.tex` | 1 | 4,363 | packed labels and help text |
| `mes_trade.tex` + `.spr3d` | 1 | 7,473 | messages + centered quad layout |
| `mes_scan.tex` | 1 | 20,802 | 48 text fragments |
| `err_connect.tex` | 1 | 1,530 | two error messages |
| `button3D.tex` | 2 | 9,676 | instruction lines, both copies |
| `select3D.tex` | 1 | 1,369 | mode title and GP message |
| `mmenu_under0.tex` | 1 | 19,067 | menu labels and BACK button |
| `CF_scanUP01.tex` | 1 | 2,739 | scan stat labels |
| `photo_UP.char` | 1 | 3,911 | model-viewer controls |
| `freeride_cardgetBG.tex` | 2 | 24,728 | CARD LOTTERY badge, both halves |
| `spotname01.tex` + `.spr3d` | 3 / 2 | 16,604 | word/venue atlas + composite fixes |
| `story_map0.tex` + `.spr3d` | 6 / 6 | 49,344 | all six map copies and sprite fixes |
| `key.char` | 2 | 1,736 | keyboard command row |
| `key_blank.char` | 1 | 868 | keyboard command row |
| `adv_font.bin` + `adv_font.tex` | 2 / 2 | 5,250 | font glyph patches |

## Grouped batches

| Batch | Patches | Changed bytes |
|---|---:|---:|
| Tutorial screens `tut_D*.scr` | 26 | 18,068 |
| Version title cards `ver*_title.char` | 9 | 228,568 |

## Intentionally unchanged UI

- `key_bg.scr` / `key_bg.char`, `menu_back0/1.scr`, `title_under0.scr`, `info_back.tex`,
  `card_back2.tex`, window textures (`menu_cardwin.tex`, `mes_scanwin.tex`,
  `card_tradewin.tex`, `CF_window.tex`) and barcode/logo assets contain no Japanese label text.
- `name_font_3d.tex` / `name_font_2d.char` are the player-name font atlas (kana + complete
  ASCII set) with metrics in `name_font.bin`.
- `card_font.tex` is the 8x16 small-font/icon atlas.
- The 12x12 kana grid in `spotname01.tex` and the kana rows in `key.char`/`key_blank.char`
  are input/name-composition fonts; the two 8px decorative sign lines in `spotname01.tex`
  remain as microtext attached to its icon graphics.
- The ~4px card microtext in `freeride_cardgetBG.tex` remains decorative art.
