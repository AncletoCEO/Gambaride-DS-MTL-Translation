# Tasks: Expansión de caracteres por página en diálogos ADT (Ganbaride)

## Prerrequisitos ya aplicados

- [x] Corregir el layout real de `adv_font.tex` (4bpp 512x256, paleta al inicio, glifos 16x16)
      y el sombreado de minúsculas (`1` contorno / `15` relleno).
- [x] Reciclar slots de kanji sin uso para puntuación faltante (`’`, `：`, `；`, `％`, `＠`, `＃`,
      `＝`, `～`) y conservarla en `textfmt.py` / `translate.py` / bundle de traducciones.

## Fase 0 — Esquema de relocación y spikes

- [x] Handoff Phase 0.1: corregir `text_payload_mask` (off-by-one) y `text_records`
      (aceptar longitudes impares/ASCII) en `tools/nds_translate/adt.py`.
- [x] Handoff Phase 0.2: implementar `parse_strict_instructions` y `collect_all_targets`
      (ABS_CODE, ABS_DATA, PC_REL_4, SELF_REL) y validar los 25 `adt_*.bin` sin bytes huérfanos
      (110,822 instrucciones parseadas).
- [x] Handoff Phase 0.3: censo de glifos usados en strings raw no-ADT y lista protegida
      (`PROTECTED_KANJI`: `仮入力号思戦手新王蛇負電面響騎鬼龍`) para no reciclar slots en uso.
- [x] Handoff Phase 0.4a: generar `out/ganbaride-full/spike-a.nds` con línea ASCII de 30 `C` y
      primer bloque de `adt_pg.bin` reemplazado por trampolín `0x0003` + 3 pantallas.
- [x] Handoff Phase 0.4b: verificar Spike A en hardware/melonDS (avance de ASCII 8 vs 16 px y
      comportamiento de `0x6001(1,0)` entre pantallas). Resultado: avance fijo 16 px; máximo
      **15 celdas por línea** (15 C entran, 30 C se cortan); `0x6001(1,0)` limpia ambas líneas;
      dos líneas de 15 D entran completas; pantalla 3 aparece y el trampolín `0x0003` retorna a la
      escena normal.

## Handoff Fase 1 — Fuente definitiva

- [x] Reemplazar el generador Pillow por `tools/nds_translate/lowercase_glyphs.py` (26 máscaras
      curadas de `fonts.NFTR` en 16×16 + `shade_clean` 4-conectado con relleno `15` y contorno `1`).
- [x] Agregar 85 entradas ASCII 1-byte `[ascii, 0x00]` en slots kanji libres verificados y
      actualizar `font.py`/`fontpatch.py` para decodificar la tabla fija por bloques de 32.
- [x] Generar preview de alineación en `out/validation/font_curated_alignment.png`.
- [ ] Handoff Fase 1.4: validar la fuente curada en hardware (requiere subir ROM por SFTP con
      confirmación previa del usuario).

## Handoff Fase 2 — Trampolín `0x0003` + paginación 15×2

- [x] Implementar `tools/nds_translate/adt_paginate.py` (paginación 15 celdas × 2 líneas,
      `compile_dialogue_block`, `patch_adt_with_trampolines`) y `tools/nds_translate/phase2.py`.
- [x] Aplicar a `adt_pg.bin` completo (32 bloques, 75 pantallas, 7 892 B → 12 492 B) y a
      `adt_00.bin` completo (1 181 bloques, 3 264 pantallas, 434 076 B → 633 744 B), con LZS
      roundtrip en cada PAZ. Resultado: `out/ganbaride-full/spike-phase2.nds`
      (SHA-1 `f4eccb036e7ee3e50cf91f32c2f213b917d960ad`), reporte en `phase2-report.json`.
- [x] Validación: 1 213 bloques compilados sin texto perdido (canonical), todas las líneas
      ≤15 celdas y pantallas ≤2 líneas, cobertura de glifos ASCII completa, saltos `0x0003`
      válidos en los 1 213 bloques; 98 tests pasan.
- [x] Preservación segura: 8 bloques de `adt_00.bin` tienen targets interiores desde `0x6400`;
      sus bytes originales se conservan (solo se reemplaza el salto inicial de 8 B) para no
      romper esas referencias. Los otros bloques usan relleno `00` inalcanzable.
- [ ] Handoff Fase 2.2: validar `spike-phase2.nds` en hardware/melonDS (RAM de `adt_00.bin`,
      menús `0x620f`/`0x6210` y batallas). Requiere confirmación del usuario antes de subir
      por SFTP.

## Fase 3 — Historia editada e integración de los 25 `adt_*.bin`

- [x] Implementar `tools/nds_translate/story_import.py`: parseo estricto de
      `out/story-review/story_edited_en.md`, validación 1:1 contra `story_pages.jsonl`,
      cobertura de glifos (`adv_font.bin`), 12 277 pantallas, override por `(member, offset)`
      en `data/ganbaride/story-edited.jsonl` + metadatos/hashes y backup no destructivo.
- [x] Extender `adt_paginate.py`: override por offset, detección de opcodes impuros y
      compilación `preserve_prefix` / `skip` / `raise`; tests de variantes editoriales y
      bloque impuro.
- [x] Documentar el bloque impuro único: `P3398`, `adt_11.bin@0x9f54..0xa044` (speaker 1),
      prefijo `0x6300`, `0x6302`, `0x6206`, `0x6303` preservado byte a byte.
- [x] Implementar `tools/nds_translate/story_build.py` y generar
      `out/ganbaride-full/ganbaride-story.nds` (134 217 728 bytes) + reporte JSON:
      4 884 bloques compilados, 12 277 pantallas, 21 940 líneas, 17 bloques con targets
      interiores preservados, 0 overflows, 0 glifos faltantes. El primer build (`85f684…`)
      fue corregido en el ítem siguiente por tamaño/RAM (SHA final
      `f6e4c3307050649c77d2d50fd5ad75c1dd78dbe4`).
- [x] Integrar la historia en el release: `story_import write` agrega metadatos de layout
      (`block_end`, `pure`, `prefix`, `preserve_interior`) y `member_blocks`; `translate.py`
      (stdlib only) aplica el override en memoria, empaqueta el código en los bytes muertos
      de cada bloque (`reclaim=True`) y recompacta el ADD. Reproduce byte a byte el ROM final
      (`f6e4c3307050649c77d2d50fd5ad75c1dd78dbe4`, 4 884 bloques / 25 miembros, 1 656 396 bytes
      expandidos, 0 missing / 0 overflows / 0 non-ASCII). Tests de integración en
      `tests/test_translate_story.py`; suite completa: 121 passed.
- [x] Corregir la pantalla negra al salir del prólogo (melonDS): causa = miembro `adt_00`
      expandido de 635 252 B + PAZ 322 680 B + miembro duplicado en el ADD (1 267 836 B).
      Fix: reutilizar bytes muertos de bloques con trampolines best-fit + ADD compacto;
      `adt_00` queda en 454 652 B / PAZ 241 904 B / ADD 653 160 B. Verificado en melonDS 1.1
      completando el prólogo y continuando por DOLL/Deliciosso sin trabarse.
- [ ] Validación visual en hardware/melonDS del ROM final (prólogo `P0001`–`P0032`,
      `P1135`, `P2271`, bloque impuro `P3398`, menús y batallas). Requiere confirmación
      antes de subir por SFTP. Verificación parcial propia en melonDS: prólogo + DOLL/Deliciosso OK.

- [x] Catalogar el esquema de operandos de los opcodes ADT que contienen offsets absolutos
      (tablas `0x621f`, `0x622a`, punteros inline `0x6222`, `0x6243`, `0x6400`, etc.) y documentar
      las posiciones de puntero válidas junto con los falsos positivos conocidos (`0x2000`,
      `0x4118`, `0x101c`, etc.).
- [x] Implementar en un script de prueba el escaneo de instrucciones ADT que identifica tokens de
      opcode, texto inline, tablas de punteros y bloques de datos sin confundir constantes con
      direcciones.
- [x] Spike 1 — ASCII 1 byte: generar una ROM de prueba con 3–4 slots ASCII de 1 byte en
      `adv_font` y un registro de diálogo con texto ASCII; verificar en melonDS/dispositivo si el
      renderer acepta esos códigos y registrar el resultado.
- [x] Spike 2 — Relocación: expandir un registro de `adt_pg.bin` en +20 y +40 bytes aplicando la
      tabla de relocación explícita; verificar en melonDS/dispositivo que la escena continúa y
      muestra el texto extra.

## Fase 1 — Repacker ADT y crecimiento de ADD

- [x] Implementar `ganbaride-expand` (módulo `tools/nds_translate/adt.py` o equivalente) para
      reescribir un miembro `adt_*.bin` con longitudes variables, manteniendo terminadores `00` y
      alineación a 4 bytes. Resuelto por `adt_paginate.patch_adt_with_trampolines` (bloques en
      pool al final del miembro, `0x0003` de ida/retorno).
- [x] Actualizar todos los offsets absolutos identificados por el esquema (tablas y operandos
      inline) al expandir/contraer texto; fallar explícitamente ante un opcode/puntero no
      catalogado en lugar de continuar a ciegas. Innecesario por el diseño de trampolín: ningún
      offset existente se desplaza; `preserve_interior` conserva los bloques referenciados.
- [x] Soportar crecimiento de miembros ADD (reconstruir tabla de offsets/tamaños del ADD,
      recompresión LZS y actualización del PAZ/FAT) manteniendo el roundtrip verificado.
- [x] Añadir tests unitarios con scripts sintéticos (mismo tamaño, mayor, menor, multi-página,
      tablas de punteros, opcode desconocido) y comprobar que los miembros originales sin cambios
      conservan su SHA-1. Cubierto por `test_adt_paginate.py`, `test_story_build.py`,
      `test_translate_story.py` y `test_adt_parser.py`; solo se reescriben los PAZ ADT.

## Fase 2 — Traducciones regeneradas con presupuestos expandidos

- [x] Integrar el repacker en el pipeline de build para aplicar presupuestos expandidos desde
      `out/ganbaride-full/mt_cache.json` sin truncar palabras ni descartar oraciones. La
      redacción final usa el override editorial `story-edited.jsonl` (más rico que `mt_cache`).
- [x] Recalcular el wrap de `linefill.py` respetando el límite visual de líneas/página del
      renderer y verificar 0 textos faltantes en prólogo y al menos una escena completa.
      `adt_paginate.paginate_english` pagina 15 celdas × 2 líneas; roundtrip canónico verificado
      en los 4 884 bloques (12 277 pantallas).
- [x] Regenerar `data/ganbaride/patches.json`, `data/ganbaride/translations.jsonl` y los reportes
      de cobertura/validación. La historia quedó separada en `story-edited.jsonl`; los datos de
      texto/UI y los reportes vigentes se validan con la suite y el build `--strict`.

## Fase 3 — Validación, documentación y cierre

- [x] Documentar el formato de relocación/repacker y los resultados de los spikes en
      `docs/ganbaride-adt.md` y `docs/workflow.md`.
- [x] Ejecutar `python -m pytest tests/` y reconstruir una ROM de prueba con `translate.py
      --strict` sin missing/overflows/non-ASCII (121 passed; 263/263 texturas; 4 884 bloques;
      SHA-1 `f6e4c3307050649c77d2d50fd5ad75c1dd78dbe4`).
- [ ] Verificar en melonDS/dispositivo (vía SFTP si corresponde): prólogo expandido, una escena
      completa y regresión de una página original; adjuntar evidencia/capturas.
- [x] Actualizar `README.md`, `docs/texture-report.md` y `docs/per-game-notes.md` con el estado
      final (o documentar limitación si algún spike/repacker queda bloqueado).

E2E no viable automático: el proyecto es una ROM de Nintendo DS sin app web ni runner E2E
declarado; la validación combina build estricto, pytest, previews y prueba manual en
melonDS/dispositivo.
