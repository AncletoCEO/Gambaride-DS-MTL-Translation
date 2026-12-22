# Workflow

## Rider Generation 1 / 2 (legacy tooling)

```powershell
# Extract strings
python -m tools.nds_translate extract "<rom>.nds" --out out/rg1

# Build translation batches
python -m tools.nds_translate batches out/rg1/manifest.json --out out/rg1/batches.jsonl

# Translate a batch manually: write id<TAB>translation, then ingest
python -m tools.nds_translate ingest out/rg1/batches.jsonl `
  --text out/rg1/translations-b0001.tsv `
  --out out/rg1/translations.jsonl `
  --existing out/rg1/translations.jsonl

# Bulk machine-assisted pass (resumable cache)
python -m tools.nds_translate mt-fill out/rg1/manifest.json `
  --out out/rg1/translations-full.jsonl `
  --existing out/rg1/translations.jsonl `
  --cache out/rg1/mt_cache.json

# Inject and validate
python -m tools.nds_translate inject "<rom>.nds" `
  --manifest out/rg1/manifest.json `
  --translations out/rg1/translations-full.jsonl `
  --out out/rg1/rg1.en.nds

python -m tools.nds_translate validate "<rom>.nds" out/rg1/rg1.en.nds `
  --manifest out/rg1/manifest.json `
  --translations out/rg1/translations-full.jsonl
```

## Ganbaride

```powershell
# Full extraction (the three legacy members + 24 adt_* story scripts)
python -m tools.nds_translate ganbaride-extract `
  "5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds" `
  --out out/ganbaride-full

# Real per-member coverage
python -m tools.nds_translate ganbaride-coverage `
  --manifest out/ganbaride-full/manifest.json `
  --translations data/ganbaride/translations-full.jsonl `
  --out out/ganbaride-full/coverage.json

# Readable dump of one script
python -m tools.nds_translate ganbaride-dump "<rom>.nds" --paz adt_pg.paz --member adt_pg.bin

# Batches and machine-assisted translation
python -m tools.nds_translate batches out/ganbaride-full/manifest.json --out out/ganbaride-full/batches.jsonl
python -m tools.nds_translate ganbaride-fill `
  --manifest out/ganbaride-full/manifest.json `
  --existing data/ganbaride/translations-full.jsonl `
  --out out/ganbaride-full/translations-filled.jsonl `
  --cache out/ganbaride-full/mt_cache.json

# Patch ADD members, recompress LZS and rebuild the Nitro FS
python -m tools.nds_translate ganbaride-inject `
  "5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds" `
  --manifest out/ganbaride-full/manifest.json `
  --translations out/ganbaride-full/translations-filled.jsonl `
  --out out/ganbaride-full/ganbaride.en.nds `
  --rebuild

# UI assets (tex\0) -> PNG + catalog
python -m tools.nds_translate ganbaride-tex-dump "<rom>.nds" `
  --out out/ui-atlas --catalog-md docs/ui-catalog.md

# Rebuild translated UI texture patches
python -m tools.nds_translate ganbaride-menu-build "<rom>.nds" `
  --out data/ganbaride/texture-patches.json
```

## Outputs

| Deliverable | Status |
|-------------|--------|
| Full text (cards + story) | **100%** — 13,652 unique / 50,420 copies; story: 4,884 blocks / 12,277 screens |
| Final ROM | `out/ganbaride-full/ganbaride-story.nds` (134,217,728 bytes) |
| Release script | `translate.py` (stdlib, no dependencies) |
| Bundled data | `data/ganbaride/patches.json` + `translations.jsonl` + `texture-patches.json` + `story-edited.jsonl` + `story-edited-meta.json` |
| Menus | translated (`tex\0` / `.char` / `.scr` patches; 263 patches / 902,198 bytes; see `docs/texture-report.md`) |

The "complete" ROM delivered earlier only patched `CardComment.bin`, `RiderName.bin` and
`adv_fixed.bin`; that is why menus and story were still in Japanese.

## Standalone script

```powershell
python translate.py "<rom>.nds" [--out <file>] [--strict]
```

It verifies the SHA-1, applies `data/ganbaride/patches.json` and the bundled translations,
relocates `.paz` files that grow, compiles and patches the story override into the 25
`adt_*.bin` members (15×2 pagination + `0x0003` trampolines reusing dead block bytes,
best-fit packed, with the ADD compacted), and writes `<rom>.en.nds`. Rebuilding the
original ROM reproduces the story build SHA-1
`f6e4c3307050649c77d2d50fd5ad75c1dd78dbe4` with 0 missing / 0 overflows / 0 non-ASCII.

## Story override regeneration (development)

```powershell
python -m tools.nds_translate.story_import write `
  --edited "out\story-review\story_edited_en.md" `
  --pages "out\story-review\story_pages.jsonl" `
  --rom "out\ganbaride-full\ganbaride.en.nds" `
  --out-data "data\ganbaride"
```

`write` stores the `(member, offset)` override plus block metadata (`block_end`, `pure`,
`prefix`, `preserve_interior`) and per-member counts in `story-edited-meta.json`.

## Legal

The original ROMs stay local as user-provided files. Generated ROMs are local build artifacts; do
not commit or redistribute them. Distribute only patches and documentation. `out/` is gitignored.
