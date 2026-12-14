# Formato de los scripts `adt_*` (modo historia)

Los 24 miembros `adt_*.bin` (y el prólogo `adt_pg.bin`) viven dentro de `adt_*.paz`
(`LZS\0` → `add\0`). Cada línea de diálogo es un registro:

```
60 FE FE  <texto Shift-JIS>  00
marcador  texto              NUL
```

- El marcador `60 FE FE` precede al texto (3 bytes).
- El texto es Shift-JIS y termina en `0x00`.
- No hay prefijo de longitud: el largo del texto es `fin - inicio`.
- Los registros son fragmentos de hasta 30 bytes (15 caracteres japoneses), no líneas completas.
- No se encontraron bytes de control dentro de los textos válidos: cualquier chunk con bytes
  `< 0x20` se descarta como falso positivo (opcodes/binario que casualmente contienen el marcador).

## Evidencia

- `adt_pg.bin` (prólogo): 99 registros válidos; el texto se lee como diálogo continuo
  (`ここは西京シティ、` → `ショッピングセンター` → …).
- `adt_00.bin`: 4.292 registros válidos sobre 13.100 coincidencias del marcador; el resto son
  binario/opcodes.
- Extracción completa: 15.648 copias `marker+nul` en 24 miembros, 9.834 strings únicos.

## Inyección

- Se reemplaza solo el rango de texto (`file_offset`, `byte_len`).
- El marcador y el `0x00` terminador quedan intactos.
- Si la traducción es más corta se rellena con `0x20`.
- Si es más larga que el presupuesto, la inyección falla (modo estricto).
- El inyector verifica que el marcador siga presente antes de escribir (`Marker mismatch`).

## Extracción

```powershell
python -m tools.nds_translate ganbaride-extract "<rom>.nds" --out out/ganbaride-full
python -m tools.nds_translate ganbaride-coverage `
  --manifest out/ganbaride-full/manifest.json `
  --translations data/ganbaride/translations-full.jsonl `
  --out out/ganbaride-full/coverage.json
```
