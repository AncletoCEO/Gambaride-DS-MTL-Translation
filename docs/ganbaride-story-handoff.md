# Handoff — Ganbaride NDS: historia editada, 25 ADT y ROM final

Documento para retomar el trabajo en una sesión nueva. Resume el estado real del repositorio
`C:\repos\gambaride translation`, los artefactos generados, las decisiones tomadas y lo que
queda validar. Leer primero `PRODUCT.md`, `AGENTS.md` y
`docs/ganbaride-deepseek-handoff.md`.

## Actualización (2026-12-19)

- Integración en el release completada: `translate.py` ya aplica `data/ganbaride/story-edited.jsonl`
  en memoria (stdlib only, sin `ndspy`) después de los parches de texto/textura. Compila los
  4 884 bloques, pagina a 15×2, empaqueta el código en los bytes muertos de cada bloque
  (trampolines `0x0003`, best-fit decreasing, overflow al final), recompacta el ADD,
  recompresa los PAZ con roundtrip LZS y reubica los PAZ crecidos.
- **Fix pantalla negra (2026-12-19):** el primer build (pool completo al final del miembro +
  miembro duplicado en ADD, `adt_00.bin` 635 252 B / PAZ 322 680 B) quedaba en pantalla negra
  al salir del prólogo en melonDS. Con `reclaim=True` y ADD compacto los 25 miembros suman
  **1 656 396 bytes** (`adt_00.bin` 454 652 B, PAZ 241 904 B, ADD 653 160 B); melonDS 1.1
  completó el prólogo y siguió por DOLL/Deliciosso sin trabarse.
- `story-edited.jsonl` ahora incluye metadatos de layout por bloque (`block_end`, `pure`,
  `prefix`, `preserve_interior`) y `story-edited-meta.json` incluye `member_blocks`.
- Reconstruir desde la ROM original con `python translate.py "<rom>" --strict` produce una ROM
  **byte a byte idéntica** a `ganbaride-story.nds` (SHA-1
  `f6e4c3307050649c77d2d50fd5ad75c1dd78dbe4`): `Patched: 50420 strings in 207 archives
  (103 appended)`, `Texture patches applied: 263/263`, `Story: 4884 blocks in 25 members`,
  `Missing: 0 | overflows: 0 | non-ASCII: 0`.
- Suite: `python -m pytest tests/ -q` → **121 passed**.
- Sigue pendiente la **pasada manual completa** en hardware/melonDS del ROM final (ver abajo).

## Estado actual (última sesión)

- **Pipeline**: `translate.py` arma la ROM en inglés con parches de texto/textura existentes;
  los diálogos ADT finales ya se compilan con `story_build.py`.
- **ROM final generada (local, sin subir por SFTP)**:
  `out/ganbaride-full/ganbaride-story.nds`
  - Tamaño: **134 217 728 bytes** (128 MB, exacto)
  - SHA-1: **`f6e4c3307050649c77d2d50fd5ad75c1dd78dbe4`**
  - Base usada: `out/ganbaride-full/ganbaride.en.nds`
  - Reporte: `out/ganbaride-full/story-build-report.json`
- **Tests**: `python -m pytest tests/ -q` → **121 passed**.
- No se hizo commit de los cambios; el working tree tiene cambios sin commitear.
- No se subió nada por SFTP después del `spike-phase2.nds`. Regla vigente: **avisar y pedir
  confirmación antes de cualquier upload SFTP** (no hardcodear credenciales en el repo; pedirlas
  al usuario si hace falta).

## Resultados de la integración de la historia

- Archivo editorial de entrada: `out/story-review/story_edited_en.md`
  - 4 884 páginas, `P0001`–`P4884`, formato estricto `### P####` + una línea en inglés.
  - 12 277 pantallas paginadas (15 celdas × 2 líneas), 21 940 líneas, 269 450 chars.
  - Cobertura ASCII: 85 glifos soportados en `adv_font.bin`, 0 caracteres sin glifo.
  - Incluye las 75 páginas que antes tenían `EN` vacío y 87 variantes editoriales para el
    mismo texto japonés.
- Índice máquina: `out/story-review/story_pages.jsonl` (id → member, paz, offset, speaker,
  japanese, english, cached, needs_translation).
- Override versionable generado:
  - `data/ganbaride/story-edited.jsonl` (4 884 entradas, clave primaria
    `(member, offset)`, incluye `source_sha256`)
  - `data/ganbaride/story-edited-meta.json` (hashes de fuentes, conteos y pantallas)
  - No se modificaron ni degradaron `data/ganbaride/translations*.jsonl`.
- `story_build.py` procesó los 25 miembros `adt_pg.bin` + `adt_00.bin`…`adt_23.bin`:
  - **4 884/4 884 bloques compilados**
  - **12 277 pantallas**, 21 940 líneas
  - **0 overflows**, **0 glifos faltantes**
  - 17 bloques con targets interiores conservados (`preserve_interior=True`)
  - Tamaño expandido total de los 25 `adt_*.bin`: **1 656 396 bytes** (`adt_00.bin`
    454 652 B; PAZ 241 904 B; ADD 653 160 B)
  - LZS roundtrip verificado en cada PAZ; parcheo crudo FAT/compact ADD; sin `ndspy.saveToFile`.
- Bloque impuro único:
  - Página **`P3398`**
  - Miembro **`adt_11.bin`**, `adt_11.paz`, offset **`0x9f54`..`0xa044`**
    (decimal `40788`..`41028`), speaker `1`
  - Opcodes no-dialogue: **`0x6300`, `0x6302`, `0x6206`, `0x6303`**
  - Están todos como **prefijo antes del primer `0x6000`**; se preserva ese prefijo byte a
    byte y se recompila el cuerpo de diálogo con política **`preserve_prefix`**.
  - No tiene targets interiores.
  - Reportado en `out/ganbaride-full/story-build-report.json` → `mixed_blocks`.
- Bloques con targets interiores: 17 en total (8 ya conocidos de `adt_00` por `0x6400` y 9
  adicionales entre otros miembros). Se conservan los bytes originales después del salto
  inicial de 8 B; el builder valida que ningún target caiga en los primeros 8 B.

## Archivos de código relevantes

- `tools/nds_translate/adt_paginate.py`
  - `paginate_english`, `compile_dialogue_block`, `encode_ascii_payload`,
    `patch_adt_with_trampolines`.
  - `build_compiled_blocks` acepta `member_name`, `english_by_offset` (prioridad sobre JA),
    `impure_policy` (`raise` / `skip` / `preserve_prefix`) y `skipped_out`.
  - Helpers `non_dialogue_instructions` / `impure_opcodes`.
  - `compile_mixed_prefix_block`: preserva prefijo no-dialogue y compila el cuerpo.
- `tools/nds_translate/story_import.py`
  - `parse_story_edited`, `load_story_pages`, `supported_ascii_codes`, `validate_story`,
    `load_override`, `write_override`, `inspect_blocks`.
  - CLI: `python -m tools.nds_translate.story_import inspect-blocks|validate|write`.
- `tools/nds_translate/story_build.py`
  - Builder de los 25 ADT + reporte JSON; CLI:
    `python -m tools.nds_translate.story_build --base-rom ... --original-rom ... --pages ... --override ... --out ... --report ...`
- `tools/nds_translate/story_export.py`: exportador previo de la historia (orden
  `adt_pg`, `adt_00`…`adt_23`; chunks de 150 páginas).
- Tests:
  - `tests/test_story_import.py` (parseo estricto, 1:1 JSONL, glifos, override, backup,
    metadatos de layout del override empaquetado)
  - `tests/test_story_build.py` (compilado sintético, prefijo impuro, saltos)
  - `tests/test_adt_paginate.py` (offset-key, políticas impuras, trampolines,
    `block_layout`)
  - `tests/test_translate_story.py` (integración release: trampolines, prefijo mixto,
    metadatos faltantes y conteo de bloques en `--strict`)
- Fases anteriores ya hechas y vigentes:
  - `fontpatch.py` + `lowercase_glyphs.py`: minúsculas curadas NFTR + `shade_clean`,
    entradas ASCII `[ascii, 0x00]` (85 glifos).
  - `phase2.py` / `spike-phase2.nds`: spike anterior de `adt_pg` + `adt_00`; fue validado
    visualmente por el usuario y sirve como referencia histórica. El ROM nuevo
    `ganbaride-story.nds` lo reemplaza para los 25 miembros.
- Docs actualizadas: `docs/ganbaride-adt.md` (Fases 2 y 3),
  `aspec/changes/ganbaride-adt-expansion/tasks.md` (ítems de Fase 3).

## Comandos para reproducir/validar

```powershell
# 0) Build completo del release (texto + texturas + 25 ADT con trampolines)
python translate.py `
  "C:\repos\nds\5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds" `
  --out "out\ganbaride-full\ganbaride-story.nds" `
  --strict

# 1) Diagnóstico de bloques impuros (solo lectura)
python -m tools.nds_translate.story_import inspect-blocks `
  --rom "C:\repos\nds\5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds" `
  --pages "out\story-review\story_pages.jsonl"

# 2) Validar el texto editado contra el índice y la fuente de la ROM base
python -m tools.nds_translate.story_import validate `
  --edited "out\story-review\story_edited_en.md" `
  --pages "out\story-review\story_pages.jsonl" `
  --rom "out\ganbaride-full\ganbaride.en.nds"

# 3) Regenerar el override versionable (hace backup si ya existe y cambia)
python -m tools.nds_translate.story_import write `
  --edited "out\story-review\story_edited_en.md" `
  --pages "out\story-review\story_pages.jsonl" `
  --rom "out\ganbaride-full\ganbaride.en.nds" `
  --out-data "data\ganbaride"

# 4) Regenerar el ROM final de los 25 ADT (dev builder; mismo SHA que translate.py)
python -m tools.nds_translate.story_build `
  --base-rom "out\ganbaride-full\ganbaride.en.nds" `
  --original-rom "C:\repos\nds\5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds" `
  --pages "out\story-review\story_pages.jsonl" `
  --override "data\ganbaride\story-edited.jsonl" `
  --out "out\ganbaride-full\ganbaride-story.nds" `
  --report "out\ganbaride-full\story-build-report.json"

# 5) Suite declarada
python -m pytest tests/ -q
```

Notas de rutas:
- La ROM original japonesa está en `C:\repos\nds\...` (fuera del repo).
- `out/` contiene artefactos generados locales; los datos versionables de la traducción
  quedan en `data/ganbaride/`.

## Qué falta / próximo paso

1. **Validación visual en hardware/melonDS de `ganbaride-story.nds`**. Todavía no se subió
   por SFTP. Probar:
   - Prólogo `adt_pg`: `P0001`–`P0032`.
   - Páginas antes faltantes: `P1135` (`adt_00`) y `P2271` (`adt_02`).
   - Bloque impuro `P3398`: `adt_11.bin@0x9f54` (verificar que el prefijo visual y el diálogo
     recompilado se comportan bien).
   - Páginas largas de `adt_00`, `adt_01`, `adt_02`, `adt_13` (varias subpáginas y
     `0x6001(1,0)` limpiando caja).
   - Menús `0x620f`/`0x6210`, batallas, guardado y retorno de escenas.
   - Riesgo de RAM mitigado con el empaquetado en bytes muertos + ADD compacto
     (`adt_00`: 454 652 B; `adt_01`: 156 060; `adt_02`: 148 292; `adt_13`: 107 712).
2. Si falla RAM/escena: revisar el reporte por miembro, considerar Opción B del handoff
   DeepSeek (reensamblador compacto / verificación de handlers en `arm9.bin`) o volver a
   `spike-phase2.nds` como referencia. No hacer parcheos masivos adicionales sin evidencia.
3. Si pasa la prueba visual:
   - Actualizar/cerrar los ítems abiertos de `aspec/changes/ganbaride-adt-expansion/tasks.md`.
   - `translate.py` ya integra `story_import`/`story_build` en el flujo de release (construye el
     mismo SHA-1 `f6e4c3307050649c77d2d50fd5ad75c1dd78dbe4` sin pasos manuales).
   - Actualizar `README.md`/docs si corresponde y preparar entrega/commit (Conventional
     Commits; no commitear ROMs ni assets extraídos).
4. Antes de subir cualquier ROM por SFTP: **avisar al usuario y esperar confirmación**.
5. Si el usuario pide nueva revisión editorial: regenerar los chunks con
   `python -m tools.nds_translate.story_export ...` (ver `docs/story-review-gemini-prompt.md`)
   y luego repetir `story_import write` + `story_build`.

## Decisiones tomadas a recordar

- El override usa **`(member, offset)`** como clave primaria para no depender del texto JA
  repetido ni de variantes editoriales de contexto.
- No tocar `data/ganbaride/translations.jsonl` ni `translations-full.jsonl`; el override es un
  archivo nuevo con hashes de trazabilidad y backup ante cambios.
- El renderer de historia usa códigos ASCII 1-byte `[ascii, 0x00]`; no volver a full-width
  para los textos de historia compilados. Límite visual confirmado: 15 celdas × 2 líneas por
  pantalla.
- Mantener `patch_adt_with_trampolines` con `preserve_interior=True` y `reclaim=True`
  para todos los bloques con referencias interiores; recompactar el ADD con
  `replace_member_compact` en lugar de duplicar el miembro; nunca usar `ndspy.saveToFile`.
- `adt_paginate.build_compiled_blocks` con override por offset debe fallar si falta una
  entrada, en vez de caer silenciosamente al `mt_cache` por JA.
