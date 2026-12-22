# Prompt para DeepSeek — ingesta e integración de `story_edited_en.md` (4,884 páginas)

> Este archivo acompaña al export editorial completo en `out/story-review/story_edited_en.md` (`P0001`–`P4884`) y a la metadata en `out/story-review/story_pages.jsonl`. Copiá el bloque de abajo y pasáselo directamente a DeepSeek junto con `out/story-review/story_edited_en.md`.

---

## Prompt listo para copiar y pegar en DeepSeek

```text
Actuá como ingeniero senior de ROM hacking de Nintendo DS trabajando en el repositorio
`C:\repos\gambaride translation` (*Kamen Rider Battle: Ganbaride Card Battle Taisen*).

Leé primero `PRODUCT.md`, `AGENTS.md`, `docs/ganbaride-deepseek-handoff.md` y revisá los archivos:
- `out/story-review/story_edited_en.md` (revisión editorial completa al inglés de las 4,884 páginas de diálogo de la historia, `P0001` a `P4884`, ya validada)
- `out/story-review/story_pages.jsonl` (índice máquina que mapea cada `id` `P####` a `member`, `paz`, `offset`, `speaker`, `japanese`, `english`, `cached`, `needs_translation`)
- `tools/nds_translate/story_export.py`
- `tools/nds_translate/adt_paginate.py`
- `tools/nds_translate/phase2.py`
- `tools/nds_translate/fontpatch.py`

### Qué contiene `out/story-review/story_edited_en.md`
- Formato estricto máquina-parseable sin encabezados ni notas: exactamente 4,884 bloques separados por línea en blanco:
  ```
  ### P0001
  <texto en inglés en una sola línea>
  ```
- Cubre el 100% de las páginas (`P0001`–`P4884`, incluyendo las 75 que antes estaban `[MISSING — translate from JA]`).
- Ya está validado contra la tabla ASCII real de `adv_font.bin` en `out/ganbaride-full/ganbaride.en.nds`:
  - 0 caracteres fuera de los 85 ASCII imprimibles soportados (sin `$ * < > \ ^ _ { | }`, sin comillas tipográficas, sin acentos, sin japonés).
  - 0 errores al pasar por `paginate_english()` + `encode_ascii_payload()` y 0 errores de roundtrip en `canonical_ws()`.
  - Longitud total: 269,450 chars vs 261,453 chars originales (+3.06%, 12,277 pantallas paginadas de 2 líneas × 15 celdas).

### Tu tarea
1. **Crear un módulo/comando importador** (p. ej. `tools/nds_translate/story_import.py`, con tests unitarios en `tests/`) que:
   - Parsee `out/story-review/story_edited_en.md` de forma estricta (`^### (P\d{4})$` + una sola línea no vacía).
   - Verifique integridad 1:1 contra `out/story-review/story_pages.jsonl`: exactamente 4,884 IDs en orden, sin faltantes ni duplicados, solo caracteres presentes en `_supported_ascii(rom)`, y sin líneas vacías ni saltos internos.
   - Genere el mapa estructurado de traducciones por `(member, offset)` (y/o actualice un override versionable en `data/ganbaride/`, sin degradar ni sobreescribir destructivamente claves existentes en `data/ganbaride/*.jsonl` sin respaldo/trazabilidad).
   - Resuelva de forma explícita los casos donde el mismo texto JA aparece en múltiples bloques (`offset`) con pequeñas variantes editoriales de contexto, usando `(member, offset)` como clave primaria al compilar `adt_*.bin` en vez de depender únicamente del string JA en `mt_cache.json`.
2. **Integrar con el compilador de diálogos y trampolines (`tools/nds_translate/adt_paginate.py` y el builder de los 25 `adt_*.bin`)**:
   - Permitir inyectar los textos de `story_edited_en.md` mediante `compile_dialogue_block` + `patch_adt_with_trampolines` en los 25 miembros (`adt_pg.bin` y `adt_00.bin`..`adt_23.bin`), preservando la verificación de `parse_strict_instructions`, `canonical_ws` y saltos `0x0003`.
   - Inspeccionar y manejar explícitamente el **único bloque impuro** detectado entre los 4,884 bloques (`4,883 pure / 1 impure` según `find_dialogue_blocks`), verificando qué opcodes contiene antes de decidir si se saltea, se compila parcialmente o se soporta en `build_compiled_blocks`.
   - Mantener intactas las reglas críticas del proyecto: no usar `ndspy.saveToFile`, conservar patching FAT/append + LZS roundtrip verificado, mantener ROM <= 128 MB y 0 colisiones de glifos con UI japonesa.
3. **Validar todo antes de cerrar**:
   - Correr `python -m pytest tests/`.
   - Generar un reporte JSON/resumen de cobertura (4,884 bloques procesados, pantallas totales, tamaño final de cada `adt_*.bin` y de la ROM final, 0 overflows, 0 caracteres sin glifo).
   - Indicar qué escenas probar en melonDS para verificación visual (incluyendo `P0001`–`P0032` en prólogo, páginas antes faltantes como `P1135`/`P2271`, y el bloque impuro).

Empezá verificando `out/story-review/story_edited_en.md` y `out/story-review/story_pages.jsonl`, identificando cuál es exactamente el bloque impuro, y proponé el plan concreto de cambios (archivos y tests) antes de parchear los 25 `adt_*.bin`.
```
