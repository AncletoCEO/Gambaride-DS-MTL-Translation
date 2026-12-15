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
| Full text (cards + story) | **100%** — 13,652 unique / 50,420 copies |
| Final ROM | `out/ganbaride-full/ganbaride.en.nds` (134,217,728 bytes) |
| Release script | `translate.py` (stdlib, no dependencies) |
| Bundled data | `data/ganbaride/patches.json` + `translations.jsonl` + `texture-patches.json` |
| Menus | translated (`tex\0` / `.char` / `.scr` patches; see `docs/texture-report.md`) |

The "complete" ROM delivered earlier only patched `CardComment.bin`, `RiderName.bin` and
`adv_fixed.bin`; that is why menus and story were still in Japanese.

## Standalone script

```powershell
python translate.py "<rom>.nds" [--out <file>] [--strict]
```

It verifies the SHA-1, applies `data/ganbaride/patches.json` and the bundled translations,
relocates `.paz` files that grow, and writes `<rom>.en.nds`.

## Legal

The original ROMs stay local as user-provided files. Generated ROMs are local build artifacts; do
not commit or redistribute them. Distribute only patches and documentation. `out/` is gitignored.
