# Kamen Rider Battle: Ganbaride — English translation

Python patcher that turns the Japanese Nintendo DS ROM of **Kamen Rider Battle: Ganbaride Card
Battle Taisen** into an English build. The user supplies the original ROM: this repository only
contains code, tests, documentation and translation data.

Current prerelease: **`0.1.0-untested`**. The patcher is standalone (Python 3.10+, standard
library only); development tooling optionally uses `ndspy` and Pillow.

## Usage

```bash
python translate.py
python translate.py "5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds"
python translate.py "path/to/rom.nds" --out "path/to/output.nds" --strict
```

- With no arguments, searches the script/current directory (recursively) for a `.nds` whose
  SHA-1 matches the supported ROM and patches it automatically.
- Writes `<rom>.en.nds` next to the input ROM unless `--out` is given.
- `--strict` fails if any string is missing/overflows, any texture patch fails, or the story
  compiler encounters an error.
- `--version` prints the patcher version.

The input ROM must match the supported SHA-1:

`029acbe552a0354d7f7ee5778524f444813d6766` (game code `B8RJ`).

The script verifies the SHA-1 before doing any work and rejects other dumps without writing
output. The original ROM is never modified; the output is a 128 MB Nitro FS image.

## Status and coverage

- **Text strings: 100%** — 13,652 unique strings / 50,420 copies (cards, names, fixed lines and
  the `adt_*` scripts). Verified by re-extracting the final ROM: **0 Japanese records remain**.
- **Story: 100%** — all 25 `adt_*.bin` scripts (`adt_pg` + `adt_00`–`adt_23`), 4,884/4,884
  dialogue blocks, 12,277 screens, 21,940 lines, 85 supported ASCII glyphs, 0 missing glyphs.
  The editorial English pass lives in `data/ganbaride/story-edited.jsonl`.
- **Fixed text and menus** — machine-assisted draft with glossary and byte-budget fitting; an
  editorial pass is still recommended for tone/fragments outside the edited story.
- **Menus/UI graphics** — 263 texture/sprite/tilemap patches, 902,198 changed bytes:
  label atlases, help screens (`story_scr4..9/11` + shared ASCII glyph atlas), player stats
  (`story_spr0.char`), battle HUD (`strategy.char`, `vs_font.char`, `menu_lump.char`,
  `vs2p_info0.char`), backup errors, tutorial screens, title subtitle, keyboard command labels,
  version cards, rider name labels (`ent_*_NL`/`stt_*_bst`), `select2D`, `photoview`, `new_ver`,
  `card_tradewin`, `sc040_09_00/02` and the other P0/P1 screens listed in
  `docs/texture-report.md`. See `docs/tex-format.md` and `docs/ui-catalog.md`.
- **Remaining later work** — Phase C (P2) dynamic card/Rider Skill banners
  (`ent_*.paz/SKL_*.tex`, `CAD_*.paz/*_HCN.tex` + `pictwatch.paz/*_HCN.tex`,
  `CAD_*_FAR*.tex`, `RSK_*.tex`, `SPD_*_SUB.tex`), optional lower half of `sp_*.tex`,
  optional `staff_roll.paz/sr_font1..3.char`; decorative microtext, 3D poster-art textures and
  brand/logo art are intentionally left unchanged (see `docs/texture-report.md`).
- **Reference build** — strict build from the supported ROM:
  SHA-1 `f6e4c3307050649c77d2d50fd5ad75c1dd78dbe4`, 134,217,728 bytes, 0 missing / 0 overflows /
  0 non-ASCII. Test suite: **121 passed**.
- **Validation** — prologue and transition into the DOLL/Deliciosso scenes were spot-checked in
  melonDS 1.1. The full manual pass (menus, battles, saves, long scenes) is still in progress;
  the GitHub release is therefore marked **untested** / prerelease.

## How the translation works (technical overview)

`translate.py` applies four layers to an in-memory copy of the supported ROM:

1. **Nitro FS / PAZ layer.** Files are found through the Nitro FAT (header offsets `0x48` /
   `0x4C`). Each `.paz` is a Natsume `LZS\0` stream that decompresses to an `add\0` archive
   (members with 32-byte table entries). The script has its own stdlib LZS decoder/encoder and
   ADD parser; it never calls `ndspy.saveToFile`, because rebuilding the Nitro filesystem
   changes file placement and breaks the game. Changed archives are patch-recompressed with a
   roundtrip check (`decompress(compress(add)) == add`). Larger archives are placed in free
   space after the highest FAT end (the story archives specifically) and the FAT entry is
   updated. If the image had to grow, the header capacity byte (`0x14`), used size (`0x80`) and
   CRC-16/ARC checksum (`0x15E`) are recalculated. The output remains 128 MB.
2. **Legacy text strings.** `data/ganbaride/patches.json` lists 50,420 in-place string patches
   for `adv_fixed.bin`, `RiderName.bin`, `CardComment.bin` and the original `adt_*` records;
   translations come from `data/ganbaride/translations.jsonl`, keyed by `tm_key`. Records use a
   marker + Shift-JIS + NUL layout (`00 60 FE FE <text> 00` for the ADT-style records); the
   script writes full-width Shift-JIS within each byte budget (padded with full-width spaces),
   verifies marker bytes and enforces the byte budget under `--strict`.
3. **Story expansion / compiler (`adt_*`).** Story dialogue is bytecode, not plain strings.
   `data/ganbaride/story-edited.jsonl` contains 4,884 entries keyed by `(member, offset)` with
   the English line plus block metadata (`block_end`, `speaker`, `pure`, `prefix`,
   `preserve_interior`). For every block the patcher:
   - compiles the English text to 1-byte ASCII payloads using the patched `adv_font.bin` /
     `adv_font.tex`, paginated at **15 cells × 2 lines per screen** (the measured renderer
     limits), emitting `0x6001(2, speaker)` to open, `0x6001(0, 0)` for line breaks,
     `0x6001(1, 0)` between screens and `0x6001(4, 0)` to close;
   - writes an in-place `0x0003` relative trampoline at the original block start instead of
     moving bytecode. All existing offsets and pointers stay valid. Interior-referenced blocks
     (17 blocks, e.g. `0x6400` targets) keep their original bytes after the initial 8-byte jump;
     the single mixed block (`P3398`, `adt_11.bin@0x9f54`) preserves its non-dialogue opcode
     prefix byte for byte;
   - packs compiled code into the dead bytes left after each block's trampoline (best-fit
     decreasing allocator), spilling only what does not fit to the end of the member; this keeps
     `adt_00.bin` at 454,652 bytes instead of 635,252 bytes and avoids the RAM black screen after
     the prologue;
   - grows the ADD member by rebuilding the ADD data area (`replace_member_compact`), shifting
     later members (map textures) to new aligned offsets instead of duplicating the old member,
     then recompresses the PAZ with the LZS roundtrip check.
   The 25 expanded members total 1,656,396 bytes; no original instruction offset is moved.
4. **UI textures and tilemaps.** `data/ganbaride/texture-patches.json` stores per-member byte
   diffs (263 patches / 902,198 bytes) generated by `tools/nds_translate/menu_edit.py` and
   applied in place. The texture module (`tools/nds_translate/tex.py`) decodes the real NDS
   `tex\0` headers: `flags` (1=A3I5, 2=2bpp, 3=4bpp, 4=8bpp, 6=A5I3), width `8 << fmt`,
   height `8 << fmt2`, palette/texel layout and the legacy `.char` / `adv_font.tex` /
   `card_font.tex` exceptions. Menu editors draw using the game's own font/atlases, preserve
   protected OAM/UV cells from `.spr2d` / `.spr3d`, respect palette transparency (including
   index 0) and add dark outlines for legibility over bright backgrounds. `adv_font.bin` maps
   the 512 glyph table; the curated 16×16 lowercase bitmaps and `shade_clean` outline rule
   (`tools/nds_translate/lowercase_glyphs.py`) add 85 printable ASCII glyphs in freed kanji slots.

### Data bundle

- `data/ganbaride/patches.json` — in-place string patch table (file/member/offset/byte budget).
- `data/ganbaride/translations.jsonl` — bundled string translations keyed by `tm_key`.
- `data/ganbaride/texture-patches.json` — byte diffs for translated UI textures/tilemaps/sprites.
- `data/ganbaride/story-edited.jsonl` — edited story override keyed by `(member, offset)`, with
  source hash and compiler metadata.
- `data/ganbaride/story-edited-meta.json` — source hashes, page/screen/line counts, per-member
  block counts.
- `data/ganbaride/translations-full.jsonl` and `manifest.json` — development artifacts (the
  manifest with original Japanese text is gitignored).

## Release

The first prerelease is a zip containing `translate.py`, `data/ganbaride/` and `README.txt`:

- `out/release/ganbaride-en-v0.1.0-untested.zip` (built locally, 4.78 MB; attach to GitHub release
  as an untested prerelease).
- The script auto-detects the supported ROM in its folder, verifies its SHA-1, and writes the
  patched `.en.nds`. No ROMs or extracted assets are included.
- The release notes and zip README mark the build **untested**: only the prologue and the
  DOLL/Deliciosso transition have been verified in melonDS so far.

## Development

```bash
python -m pip install -r requirements.txt   # ndspy + pytest for development only
python -m pytest tests/
python -m tools.nds_translate ganbaride-extract "<rom>.nds" --out out/ganbaride-full
python -m tools.nds_translate ganbaride-coverage --manifest out/ganbaride-full/manifest.json \
  --translations data/ganbaride/translations-full.jsonl
python -m tools.nds_translate ganbaride-bundle --manifest out/ganbaride-full/manifest.json \
  --translations data/ganbaride/translations-full.jsonl --out-dir data/ganbaride
python -m tools.nds_translate.story_import write --edited out/story-review/story_edited_en.md \
  --pages out/story-review/story_pages.jsonl --rom out/ganbaride-full/ganbaride.en.nds \
  --out-data data/ganbaride
python -m tools.nds_translate.story_build --base-rom out/ganbaride-full/ganbaride.en.nds \
  --original-rom "<rom>.nds" --pages out/story-review/story_pages.jsonl \
  --override data/ganbaride/story-edited.jsonl --out out/ganbaride-full/ganbaride-story.nds \
  --report out/ganbaride-full/story-build-report.json
python -m tools.nds_translate ganbaride-menu-build "<rom>.nds" \
  --out data/ganbaride/texture-patches.json
```

The release path itself never imports development dependencies; `ndspy` and Pillow are only used
in the extraction/authoring tools and tests.

## Project layout

- `translate.py` — standalone release patcher (stdlib only, auto ROM discovery, SHA check).
- `tools/nds_translate/` — extractor, injector, ADT compiler/packer, texture/UI editors, font
  tools, story import/build, LZS/ADD helpers.
- `data/ganbaride/` — bundled patch tables, translations, story override, metadata.
- `docs/` — technical references: `ganbaride-adt.md` (story bytecode/compiler/trampolines),
  `tex-format.md` + `texture-report.md` (UI texture format and coverage), `ui-audit-report.md`
  + `ui-audit-verification.md` (UI audit/fixes), `workflow.md`, `per-game-notes.md`,
  `glossary-en.md`, `rom-support.md`, and handoff notes.
- `tests/` — pytest suite with synthetic ROM/ADD/ADT fixtures (121 tests).
- `aspec/` — spec-driven change artifacts and accepted specs.

## License

The patching code, tests, documentation and translation data in this repository are released
under the **MIT License** — see [LICENSE](LICENSE). The original game ROM and extracted assets
are not part of the repository and remain the property of their respective rights holders; you
must supply your own legally obtained ROM.

## Legal

Original ROMs and assets are never committed or distributed. This repository distributes only
tools and translation data. You must own the original game.
