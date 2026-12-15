# Tasks: Expand story-text capacity (Ganbaride)

> Delta parcial documentado para la parte de fuente entregada; el cambio se archiva sin aplicar las
> fases de descubrimiento del VM y repacker, que quedan pendientes.

> **Nota (2026-12-15):** auditoría de `data/ganbaride/translations-full.jsonl`: 417 líneas quedan en
> blanco y hay líneas truncadas a mitad de palabra (p. ej. `ここは` → `Ｈｅｒ`); varias páginas
> descartan las palabras inglesas sobrantes porque los presupuestos japoneses no alcanzan
> (p. ej. la intro de DOLL ocupa ~110 caracteres y sólo caben ~68). Las traducciones por página
> están en `out/ganbaride-full/mt_cache.json` (4811 grupos de `linefill.group_pages`), listas
> para regenerar offline cuando el repacker amplíe los presupuestos.
>
> **Archive (2026-12-15):** se archivó la parte entregada (glifo de espacio y minúsculas de ancho
> completo en `adv_font`, más el formato de texto); las fases de descubrimiento del VM y repacker
> quedan pendientes como seguimiento fuera de este archive.

## Phase 0 — Script VM discovery

- [ ] Catalog every opcode around `adt_*` records (`00`, `02`, `04`, `16 FE FE`, `62 FE FE`,
      `63 FE FE`, …) with a dump tool and samples from two scenes.
- [ ] Determine whether the `u32` values after `62/63 FE FE` are file offsets, resource IDs or RAM
      addresses (compare against member size and known strings/textures).
- [ ] Check for absolute jumps/pointers into the script stream; document control flow.
- [ ] Write the findings in `docs/ganbaride-adt.md`.

## Phase 1 — Expansion viability test

- [ ] Patch one prologue record with +20 and +40 bytes (shift the rest of the stream) and test in
      the emulator: does the scene continue correctly?
- [ ] Test a record at the end of a page and one before a scene change.
- [ ] Record the result (works / breaks / partially) with screenshots.

## Phase 1b — Font code-width test

- [ ] Replace 3-4 unused kanji slots with 1-byte ASCII codes (`A`, `B`, `C`) and paste their
      glyphs into `adv_font.tex`; render a test record with ASCII codes and check in the emulator
      whether the renderer accepts 1-byte codes.
- [ ] If accepted, measure the capacity gain (2x) and use ASCII codes for all English text.
- [ ] If not, use 2-byte full-width lowercase (`ａ`–`ｚ`) and keep the current budgets.

## Phase 2 — Repacker

- [ ] Implement `ganbaride-expand`: rewrite an `adt_*.bin` member with variable line lengths,
      keep the `00` terminators and opcodes, and patch absolute references if they exist.
- [ ] Grow the ADD member and recompress the LZS; relocate the `.paz` when needed (existing
      patcher path).
- [ ] Unit tests with synthetic scripts (same length, longer, shorter, multi-page).

## Phase 2b — Mixed-case and space glyph

- [x] Fix missing-glyph squares: map `U+3000` to a blank glyph (replace the `乙` slot in
      `adv_font.bin` and clear its atlas cell in both `adv_cmn0.paz` and `adv_cmn1.paz`).
- [x] Inspect `fonts.NFTR`: it does not use the standard CMAP/CWDH/GLIF layout, so lowercase
      glyphs were generated with Pillow's bitmap font, scaled/bolded to the 8x16 cell.
- [x] Pick 26 unused kanji slots in `adv_font.bin` and replace them with full-width lowercase
      `ａ`–`ｚ`, copying the bitmaps into `adv_font.tex` (both `adv_cmn` copies).
- [ ] Verify in the emulator that `Hello World` renders with real lowercase.
- [x] Update `textfmt.to_fullwidth` to map `a`–`z` to `ａ`–`ｚ` instead of uppercasing.
- [x] Re-run the story translations preserving original case (regenerated from the MT cache).

## Phase 3 — Translation with real budgets

- [ ] Regenerate the page translations without the per-line squeeze; enforce the renderer's
      characters-per-line limit.
- [ ] Editorial pass over prologue and two scenes.
- [ ] Emulator QA; document remaining limits (box width, memory).

## Fallback (only if expansion fails)

- [ ] Add ASCII glyphs to `adv_font` (replace unused slots, draw Latin glyphs) for 1-byte text.
- [ ] Re-run the pipeline with ASCII budgets.

## Close

- [x] Update `README.md`, `docs/workflow.md`, `docs/per-game-notes.md`.
- [x] Commit and push; archive with the user's validation (2026-12-15).
