# Kamen Rider Battle: Ganbaride — English translation

Python patcher that turns the Japanese Nintendo DS ROM of **Kamen Rider Battle: Ganbaride Card
Battle Taisen** into an English build. The user supplies the original ROM: this repository only
contains code, tests, documentation and translation data.

## Usage

```bash
python translate.py "5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds"
```

- Writes `...en.nds` next to the input ROM.
- `--out path/rom.nds` to choose the output path.
- `--strict` to fail when a string is missing or does not fit the byte budget.

Requires **Python 3.10+** (standard library only).

The ROM must match the supported SHA-1:
`029acbe552a0354d7f7ee5778524f444813d6766` (game code `B8RJ`). Any other version is rejected
without writing output.

## Status

- **Text: 100%** — 13,652 unique strings / 50,420 copies (cards, names, fixed lines and the 24
  `adt_*` story scripts). Verified by re-extracting the final ROM: **0 Japanese records remain**.
- **Translation**: machine-assisted draft with glossary and byte-budget fitting. An editorial pass
  is recommended for tone and fragments.
- **Menus/UI**: rendered as graphics (`tex\0` / `.char` / `.scr`). The decoder and catalog live in
  `docs/tex-format.md` and `docs/ui-catalog.md`; translated label atlases, tutorial screens,
  version cards, keyboard commands and sprite-table fixes are listed with byte counts in
  `docs/texture-report.md` (73 patches, 428,076 changed bytes). Remaining items are decorative
  microtext and the manual emulator visual pass.
- **Story font**: the story renderer only maps the characters listed in `adv_font.bin`
  (full-width Latin, digits, kana and a limited kanji set). ASCII text renders as squares; the
  encoder must emit supported full-width characters. See `docs/ganbaride-adt.md`.
- **Output size**: 134,217,728 bytes (128 MB). The patcher relocates `.paz` files that grow,
  updates the FAT, the header capacity (`0x14`), the used size (`0x80`) and the header CRC. The
  original ROM is never modified.

## Data

- `data/ganbaride/patches.json`: patch table (file, member, offset, byte budget).
- `data/ganbaride/texture-patches.json`: byte diffs for translated UI textures, sprite tables,
  `photo_UP.char`, keyboard command labels, tutorial screens and version title cards.
- `data/ganbaride/translations.jsonl`: bundled translations keyed by `tm_key`.
- `data/ganbaride/translations-full.jsonl` and `manifest.json`: development artifacts
  (the manifest with the original Japanese text is gitignored).

## Development

```bash
python -m pip install -r requirements.txt
python -m pytest tests/
python -m tools.nds_translate ganbaride-extract "<rom>.nds" --out out/ganbaride-full
python -m tools.nds_translate ganbaride-coverage --manifest out/ganbaride-full/manifest.json \
  --translations data/ganbaride/translations-full.jsonl
python -m tools.nds_translate ganbaride-bundle --manifest out/ganbaride-full/manifest.json \
  --translations data/ganbaride/translations-full.jsonl --out-dir data/ganbaride
```

## Legal

Original ROMs and assets are never committed or distributed. This repository distributes only
tools and translation data. You must own the original game.
