# Tasks: Traducción completa al inglés de Kamen Rider Battle — Ganbaride (NDS)

> Cada tarea deja evidencia verificable (test, reporte, archivo generado o captura de emulador).
> La entrega es un CLI standalone para release; el repo no incluye ROMs ni assets.
>
> **Test automation:** E2E no viable: el proyecto no expone comportamiento web (herramienta de
> parcheo de ROMs); la verificación es estructural (`pytest`) y manual en emulador.
> **Format check:** not-configured (el proyecto no declara formatter).

## Fase 0 — Descubrimiento y verificación previa (bloquea la traducción masiva)

- [x] Congelar la ROM soportada: SHA-1 `029acbe552a0354d7f7ee5778524f444813d6766`, código `B8RJ`
      y tamaño en `docs/rom-support.md`.
- [x] Implementar cobertura por miembro (`ganbaride-coverage`) y guardar el reporte que demuestra
      el estado previo (3 miembros traducidos, `adt_*` sin tocar).
- [x] Documentar la estructura de `adt_*` (marcador `60 FE FE`, terminador `0x00`, sin control
      codes en texto válido, registros de hasta 30 bytes) en `docs/ganbaride-adt.md`.
- [x] Volcado legible de `adt_pg.bin` y `adt_00.bin` (`ganbaride-dump`) con revisión manual.
- [x] Decodificar el layout principal de `tex\0` y validarlo visualmente en `menu_card.tex`,
      `menu_card2.tex`, `button3D.tex`, `info_back.tex` y `adv_font.tex`.
- [x] Roundtrip de textura byte-idéntico (`replace_pixels`) en assets reales y tests sintéticos.
- [x] Resolver ventanas con paleta chica (`menu_cardwin.tex`, `mes_scanwin.tex`, `card_font.tex`):
      verificadas como gráficas sin texto editable; `card_font.tex` documentada como `SmallFont` y
      los assets quedan intactos.
- [x] Decodificar `.char` (`fmt=256`, teclado/títulos) y `.scr`.
- [x] Catalogar assets de UI: `docs/ui-catalog.md` + PNGs en `out/ui-atlas`.
- [x] Mapear pantalla ↔ asset ↔ región de cada etiqueta (catálogo y composición de records
      verificada); capturas comparativas de emulador pendientes en la tarea siguiente.
- [ ] Verificar en emulador título, menú principal, batalla/deck y opciones.

## Fase 1 — Extracción ampliada

- [x] Extender `scanner`/`ganbaride` para extraer `adt_*` (`scan_marker_nul`).
- [x] Manifiesto schema v2 con `format` (`raw` / `marker+nul`) y `prefix_offset`.
- [x] Extraer los 24 `adt_*` + `adt_pg.bin`: 15.648 copias / 9.834 strings únicos nuevos.
- [x] Deduplicar por `tm_key`, reutilizar la memoria de traducción y generar 65 lotes.
- [x] Extracción completa: 13.652 unique / 50.420 copias en 28 miembros.
- [x] Tests sintéticos del formato `marker+nul`, cobertura, fill y bundle.

## Fase 2 — Inyección, padding y validación estructural

- [x] Inyector `marker+nul`: solo el rango de texto, `0x00` intacto, padding con `0x20`.
- [x] Reporte de overflows por archivo (`ganbaride-coverage`).
- [x] Roundtrip LZS/ADD por cada `.paz` tocado; aborta sin escribir si falla.
- [x] Tamaño de salida válido: `inject_rebuild` paddea al tamaño original; `translate.py` reubica
      los `.paz` que crecen y actualiza la FAT.
- [ ] Test no-op dedicado de Ganbaride (originales → ROM byte-idéntica).
- [x] Test de inyección corta automatizado (`test_short_translation_is_padded`).
- [x] Test de overflow dedicado (`test_overflow_is_blocked`, `test_encode_payload_overflow`).
- [x] Verificación de re-extracción: la ROM final no contiene registros japoneses.
- [x] Verificar el marcador antes de escribir (`Marker mismatch`).

## Fase 3 — Traducción de la historia

- [x] Traducir los 9.834 strings de historia con `ganbaride-fill` (borrador asistido por máquina,
      lotes de 40 líneas consecutivas, ajuste al presupuesto mínimo por texto).
- [x] Resolver overflows: 0 (13.652 strings escritos, `coverage ok: True`).
- [x] Reintentar líneas que volvían sin traducir (74 casos resueltos uno por uno).
- [ ] Ampliar el glosario con términos vistos en `adt_*`.
- [ ] Pasada editorial de consistencia (nombres, tono, fragmentos).
- [ ] Playtest de una escena completa en emulador.

## Fase 4 — Menús y UI gráficos

- [x] Completar decode de paletas chicas y `.char`/`.scr`.
- [x] Implementar pipeline PNG → índices → `replace_pixels` → ADD/LZS.
- [x] Traducir las etiquetas del catálogo (atlas de palabras `menu_card.tex` incluido; 73 patches
      de textura en `data/ganbaride/texture-patches.json`).
- [x] Redibujar con la fuente del juego (`adv_font.tex` tiene glifos ASCII) y revisar la composición
      de records; quedan capturas de emulador.
- [x] Reinsertar los assets y validar roundtrip.
- [ ] Playtest con capturas comparativas.
- [x] Documentar limitaciones (`docs/tex-format.md`, `docs/texture-report.md`).

## Fase 5 — CLI standalone y release

- [x] Parser FAT propio: `translate.py` no requiere `ndspy` (trabaja por `file_id`).
- [x] `translate.py <rom.nds> [--out <archivo>] [--strict]`: verifica SHA-1, aplica parches y
      escribe `<rom>.en.nds`.
- [x] Bundle de datos (`patches.json` + `translations.jsonl`) y ejecución offline sin dependencias.
- [x] Manejo de errores: ROM faltante, SHA-1 no soportado, marcador roto, roundtrip LZS, overflow.
- [x] README de uso y estado.
- [ ] Generar zip de release cuando exista el repositorio en GitHub.
- [ ] Probar en una carpeta limpia con la ROM del usuario.

## Fase 6 — QA y cierre

- [x] `python -m pytest tests/` en verde (63 tests).
- [x] Ciclo completo desde cero: ROM original → `translate.py` → ROM EN (50.420 strings).
- [ ] Checklist de emulador (arranque, título, menús, prólogo, batalla, cartas, password).
- [x] Reporte de cobertura final (`out/ganbaride-full/coverage-full.json`, 100%).
- [x] Repo sin ROMs ni assets (`git status` + `.gitignore`).
- [x] Documentar el estado final en `docs/per-game-notes.md` y `docs/workflow.md`.
- [x] Archivar el change con `/cleto-archive` (2026-12-15).
