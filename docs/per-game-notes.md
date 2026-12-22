# Per-game notes

## Environment

- Windows, Python 3.13, `ndspy` 4.2, `pytest` 8.
- ROMs remain in the repository root and are never modified in place.
- The pipeline writes generated artifacts to `out/`.

## Rider Generation 1 (`5809`, code `TAKJ`)

- Nitro FS, 3,400 files.
- Dialogue format: `u8 byte_length` + Shift-JIS text.
- Extraction with the allowlisted text directories:
  - 4,601 candidate strings, 56,259 characters, 1,815 unique strings.
  - 29 files with text.
  - By directory: Event 4,335, WorldMap 88, Password 64, Shop 61, Bonus 53.
- The initial exploratory scan reported 3,532 strings / 1,470 unique because it only
  accepted pure Japanese pairs and missed ellipses, punctuation and mixed strings. The
  production scanner accepts printable Shift-JIS units and rejects binary-looking text
  (half-width katakana, suspicious ASCII, ASCII-heavy runs, repeated characters).
- `01_00.dat` verification: 241 strings, 241/241 length prefixes match the byte length.
- Budget report: 1,815 unique strings, 35 with `byte_len <= 8` (the tight cases).
- Font spike: `out/spike-rg1-font.nds` replaces one string with `THIS IS A TEST` and passes
  the structural validator. Emulator rendering is still pending (see `tasks.md`).
- Translation status: all 1,815 unique strings / 4,601 instances translated to English ASCII.
  Final ROM: `out/rg1/rg1.en.nds` (strict injection, validator OK, 112,378 changed bytes).
  The final ROM boots in melonDS and reaches the title screen; dialogue navigation is the
  remaining manual check.

## Rider Generation 2 (`6657`, code `TRGJ`)

- Nitro FS, 9,149 files.
- Same length-prefixed Shift-JIS format.
- Extraction:
  - 17,338 candidate strings, 209,597 characters, 5,946 unique strings.
  - 30 files with text.
  - By directory: Event 16,018, Gallery 1,046, Password 208, Bonus 53, Stage 13.
- The initial exploratory scan reported 12,724 strings / 4,538 unique for the same reason as
  RG1 (pure-pair scanner). The production scanner captures punctuation and mixed text.
- Budget report: 5,946 unique strings, 111 with `byte_len <= 8`.
- Gallery contains short fragments and names; review them in context before translating.
- Translation status: all 5,946 unique strings / 17,338 instances translated to English ASCII.
  Final ROM: `out/rg2/rg2.en.nds` (strict injection, validator OK, 418,925 changed bytes;
  SHA-1 `17b6de8f0caeeede33e37bac615effae71099cd8`). The final ROM boots in melonDS.
  Translation was machine-assisted with glossary and byte-budget fitting; a manual editorial
  pass is still recommended for tone and fragments.

## Font support

- `Font1212.NFTR` and `Font1010.NFTR` contain an ASCII CMAP block for `0x20..0x7E`.
- The block is a direct mapping to glyph indices `0..94`.
- Decoding those glyph bitmaps shows real ASCII shapes (`space`, `!`, `0`, `A`, `B`, `Z`, etc.),
  so ASCII injection is supported without a font patch.
- The loading/extraction of the ROM and the partial injection were validated structurally in
  `out/rg1/rg1.partial.en.nds` (661 translated instances, validator OK).
- melonDS was installed and the game boots. Automated navigation to the first dialogue was not
  reliable (touch/button focus), so the visual confirmation is still a manual step.

## Ganbaride (`5136`, code `B8RJ`)

- 64 MiB ROM, 1,506 filesystem entries, 1,490 `.paz` files.
- `.paz` starts with `LZS\0`; decompression yields `add\0` archives.
- Only **6 `.paz`** contain the legacy text members (`adv_fixed.bin`, `RiderName.bin`,
  `CardComment.bin`); they were the only ones translated by the previous change
  (3,818 unique / 34,772 copies).
- Text is Shift-JIS inside three members:
  - `CardComment.bin`: 3,710 unique strings.
  - `RiderName.bin`: 79 unique / 106 runs.
  - `adv_fixed.bin`: 29 unique / 36 runs.
- **Correction (2026-12-14):** the previous delivery was not complete. It only covered those three
  members. The generated ROM boots, but the story and all menus remain in Japanese:
  - `adt_*.bin` (25 members: `adt_pg.bin` + `adt_00..23.bin`): 15,648 copies / 9,834 unique
    strings that were never extracted. Format: `60 FE FE` + Shift-JIS + `00` (see
    `docs/ganbaride-adt.md`).
  - Menus/UI are graphics, not text: `tex\0` atlases and `.scr`/`.char` tilemaps
    (see `docs/tex-format.md` and `docs/ui-catalog.md`).
  - Full extraction today: **13,652 unique / 50,420 copies** across 28 members.
- **Current state (2026-12-14, evening):** text extraction and translation are complete.
  - 13,652 unique strings / 50,420 copies, 28 members.
  - Coverage 100% (`out/ganbaride-full/coverage-full.json`): 0 missing, 0 overflows.
  - Final ROM generated with the standalone `translate.py`:
    `out/ganbaride-full/ganbaride.en.nds`, 134,217,728 bytes (128 MB, capacity `0x14`=10),
    50,420 strings patched in 31 archives, 31 `.paz` relocated, header CRC recalculated.
  - Verification: re-extraction of the final ROM → **0 Japanese records** across all 1,490 `.paz`.
  - The translation is a machine-assisted draft (1–15 character fragments); an editorial pass is
    recommended.
  - **Known issue (resolved):** the story renderer does not map ASCII, so ASCII injections rendered
    as squares. Story payloads are now converted to full-width Latin (`textfmt.py`).
  - **Page-aware pass:** records are grouped by script page (opcode `0x04`) and translated as one
    sentence; the English text is word-wrapped back into the original per-line budgets. See
    `tools/nds_translate/linefill.py`.
  - Context and official terms come from the Ganbaride Wiki (*Story Summary* and *Menu
    Translations*), recorded in `docs/glossary-en.md`.
  - **Menu approach:** `adv_font.bin` lists 512 glyphs in atlas order (32 columns x 16 rows,
    16x16 cells) and `adv_font.tex` is the matching 4bpp 512x256 linear atlas (palette first,
    16 shade levels/banks; glyphs use outline/shade/fill nibbles). `tools/nds_translate/font.py`
    loads the font and renders text with the game's own glyphs, so UI textures can be redrawn in
    English with the original look.
- Menus/UI: graphics. `tex\0` atlases, `.char` tilemaps and `.spr3d` layouts are translated by
  the byte patches in `data/ganbaride/texture-patches.json` (see `docs/texture-report.md`,
  `docs/tex-format.md`). This covers the word atlases, stat/help labels, keyboard command row,
  26 tutorial screens, nine version title cards, photo/model-viewer controls, and the sprite-table
  fixes for overlapping `mes_trade` / `story_map0` / `spotname01` composites. Remaining are
  decorative microtext lines and the manual emulator checklist.
- **Story dialogue (2026-12-19):** the 25 `adt_*.bin` scripts are rebuilt by `translate.py` from
  `data/ganbaride/story-edited.jsonl` (4,884 blocks, 12,277 screens at 15×2 cells, 1-byte ASCII
  glyphs, `0x0003` trampolines packed into reclaimed dead block bytes with compacted ADD). The
  strict release build reproduces `ganbaride-story.nds` byte-for-byte (SHA-1
  `f6e4c3307050649c77d2d50fd5ad75c1dd78dbe4`, 1,656,396 expanded member bytes); melonDS testing
  reached DOLL/Deliciosso after the prologue, while the full manual pass remains pending.

## Known limitations

- The allowlist currently excludes `Stage/Map`, `CharaSelect` and other binary-heavy
  directories. Stage name lists are included only if they match the text scanner; they may need
  a dedicated parser later.
- Some strings are fragments with leading/trailing full-width spaces (especially Gallery and
  Shop). They are kept as-is; translation should preserve the spacing intent.
- The emulator checklist and `ds-translate` visual review are manual steps and remain pending.
