# Workflow

## Rider Generation 1 / 2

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
# Extracción completa (3 miembros de texto + 24 scripts adt_*)
python -m tools.nds_translate ganbaride-extract `
  "5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds" `
  --out out/ganbaride-full

# Cobertura real por miembro
python -m tools.nds_translate ganbaride-coverage `
  --manifest out/ganbaride-full/manifest.json `
  --translations data/ganbaride/translations-full.jsonl `
  --out out/ganbaride-full/coverage.json

# Volcado legible de un script
python -m tools.nds_translate ganbaride-dump "<rom>.nds" --paz adt_pg.paz --member adt_pg.bin

# Lotes y traducción asistida
python -m tools.nds_translate batches out/ganbaride-full/manifest.json --out out/ganbaride-full/batches.jsonl
python -m tools.nds_translate mt-fill out/ganbaride-full/manifest.json `
  --out out/ganbaride-full/translations-full.jsonl `
  --cache out/ganbaride-full/mt_cache.json

# Patch ADD members, recompress LZS and rebuild the Nitro FS (padded)
python -m tools.nds_translate ganbaride-inject `
  "5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds" `
  --manifest out/ganbaride-full/manifest.json `
  --translations out/ganbaride-full/translations-full.jsonl `
  --out out/ganbaride-full/ganbaride.en.nds `
  --rebuild

# Assets de UI (tex\0) → PNG + catálogo
python -m tools.nds_translate ganbaride-tex-dump "<rom>.nds" `
  --out out/ui-atlas --catalog-md docs/ui-catalog.md
```

## Outputs

| Entrega | Estado |
|---------|--------|
| Texto completo (cartas + historia) | **100%** — 13.652 unique / 50.420 copias |
| ROM final | `out/ganbaride-full/ganbaride.en.nds` (71.031.326 bytes) |
| Script de release | `translate.py` (stdlib, sin dependencias) |
| Datos bundleados | `data/ganbaride/patches.json` + `translations.jsonl` |
| Menús | son texturas `tex\0`; pendiente de redibujo (ver `docs/tex-format.md`) |

El ROM "completo" que se entregó antes solo parcheaba `CardComment.bin`, `RiderName.bin` y
`adv_fixed.bin`; por eso los menús y la historia seguían en japonés.

## Script standalone

```powershell
python translate.py "<rom>.nds" [--out <archivo>] [--strict]
```

Verifica el SHA-1, aplica `data/ganbaride/patches.json` y las traducciones, reubica los `.paz` que
crecen y escribe `<rom>.en.nds`.

## Legal

The original ROMs stay in the repository root as user-provided local files. Generated ROMs in
`out/` are local build artifacts; do not commit or redistribute them. Distribute only patches
and documentation. `out/` is ignored by `.gitignore`.
