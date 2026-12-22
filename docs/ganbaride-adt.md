# `adt_*` script format (story mode)

The 24 `adt_*.bin` members (plus the `adt_pg.bin` prologue) live inside `adt_*.paz`
(`LZS\0` → `add\0`). Each dialogue line is a record:

```
60 FE FE  <Shift-JIS text>  00
marker    text               NUL
```

- The `60 FE FE` marker precedes the text (3 bytes).
- The text is Shift-JIS and ends with `0x00`.
- There is no length prefix: the length is `end - start`.
- Records are fragments of up to 30 bytes (15 Japanese characters), not full lines.
- No control bytes were found inside valid text: any chunk containing a byte `< 0x20` is rejected
  as a false positive (binary data or opcodes that happen to contain the marker).

## Relocation analysis (Phase 0)

The script is a bytecode stream whose dword instructions use `FE FE` in bytes 2–3. Text payloads
(`ADT_MARKER` + SJIS + `00`, padded to 4 bytes) are inline operands of opcode `0x6000`; inserting
bytes shifts every later byte, so absolute offsets must be relocated.

Absolute pointer contexts observed across all 25 `adt_*` members (candidate = aligned u32 outside
text payload pointing to an opcode start):

- `0x621f`: header words + pointer table (e.g. `mode=0`, `count=9`, then `count` command
  pointers). Tables at `0x4d5fc`, `0x4dcf0`, `0x4dd20`, … in `adt_00.bin`.
- `0x6222`: two inline pointers at operand offsets `+12` and `+16` (e.g. `adt_00@0x66bac`).
- `0x622a`: variable offset table between the opcode and the next instruction token.
- `0x0003` (`+4`), `0x0004` (`+4`), `0x6400` (`+8`) and other command/table operands.
- `0x6243`: `opcode, id, value, 0`; ids `7–9` hold code pointers while other ids store small
  constants (e.g. `0x3000`, `0x106`), so relocation must use the id, not just the value.

Known decoy constants that happen to equal opcode offsets must **not** be relocated:
`0x2000` (743× in `0x6301/0x6303`), `0x4118` (652× in `0x6600/0x6608/0x650x`), `0x101c` (309×
in `0x6302/0x6303`), `0x30000` (151× in `0x622e`), `0x10024` (151× in `0x6303`).

An automatic context scan across all ADT files found 107 `(opcode, operand-offset)` contexts; the
largest are the decoys above, followed by real pointer contexts (`0x6243`, `0x0003`, `0x6222`,
`0x6400`, `0x0004`, `0x621f`, `0x622a`). The repacker must fail on any unclassified offset
instead of rewriting it heuristically.

### Spike results (device)

- **ASCII 1-byte:** after adding table entries, `C`/`D` encoded as `43 00`/`44 00` rendered in
  game while `A`/`B` encoded as `00 41`/`00 42` rendered as placeholder squares. The renderer
  accepts 1-byte ASCII codes mapped to **little-endian** font-table entries (`[ascii, 00]`).
  Spike A showed 30 ASCII codes still clip at the screen edge, so 1-byte codes keep the 16 px
  glyph advance: they reduce byte payload but do not increase visible cells per line. Confirmed
  visual line limit: **15 cells** (15 C fit; 30 C clips to the first 15).
- **`0x6001(1, 0)` between screens:** moves to the next screen and clears both lines (no
  overlapping text with the prior screen); two 15-glyph lines render completely and screen 3
  displays before the close/return.
- **Trampoline `0x0003`:** replacing the first `adt_pg.bin` dialogue block with a jump to an
  end-of-member pool and a return jump resumed the normal scene correctly. Phase 0 is complete.
- **Text record padding:** any embedded `00` inside a record makes the VM misalign the next
  instruction and skip scenes. Translations must fill the full original/expanded text budget
  (full-width spaces) with the terminator only at the budget end.
- **Visual width:** a single dialogue line shows at most ~15 full-width glyph cells (~30 bytes);
  expanding a record beyond that clips at the right edge. Expansion must add lines/pages or use
  narrower tokens, not widen an individual line past the renderer limit.
- **Relocation smoke test:** expanding the `adt_pg.bin` first record by +20/+40 bytes and growing
  its ADD member kept the scene running once padding was fixed; `adt_pg.bin` has no non-decoy
  pointers into its text tail (pointers target config blocks before the first record).

### Parser estricto y targets (Fase 0)

Se implementó `parse_strict_instructions` en `tools/nds_translate/adt.py` con:
- 81 opcodes de longitud fija y 9 variables (`0x6000`, `0x6238`, `0x621f`, `0x622a`, `0x620f`,
  `0x6210`, `0x000f`, y `0x0000`/`0x0003` que absorben datos inline hasta el próximo opcode).
- 110,822 instrucciones parseadas sobre los 25 ADT, cubriendo desde el primer opcode hasta el final
  sin bytes huérfanos.
- `collect_all_targets`: `0x0003`/`0x0004` son PC-relativos (`op+4+i32`); `0x0009` (`+8`),
  `0x000d` (`+20`), `0x6210` (`+4`), `0x622a` (entrada+signed) y `0x000f` (tabla) son
  auto-relativos; `0x621f`, `0x6222` y `0x6243` (ids 7–9) son absolutos; `0x620f` apunta a datos
  en `0x6210`.
- En `adt_pg.bin` el bloque de diálogo `0x454..0x570` no tiene targets interiores, habilitando el
  trampolín `0x0003`.
- Censo de glifos: `PROTECTED_KANJI` (`仮入力号思戦手新王蛇負電面響騎鬼龍`) evita reciclar kanji
  usados por strings raw (`CardComment`, etc.); quedan 258 slots kanji originales, de los cuales
  los 34 reciclados actuales ya excluyen esos 17.

## Fase 2 — Spike de trampolines y paginación

- `tools/nds_translate/adt_paginate.py` implementa `paginate_english` (15 celdas × 2 líneas),
  `compile_dialogue_block` (ASCII 1-byte rellenado con espacios a múltiplo de 4) y
  `patch_adt_with_trampolines`.
- `tools/nds_translate/phase2.py` genera `out/ganbaride-full/spike-phase2.nds` aplicando el
  compilador a `adt_pg.bin` y `adt_00.bin` completos desde la ROM traducida, usando la ROM
  original sólo para recuperar las claves de `mt_cache.json`.
- Resultados: `adt_pg.bin` 32 bloques / 75 pantallas / 7 892→12 492 B; `adt_00.bin`
  1 181 bloques / 3 264 pantallas / 434 076→633 744 B. Ocho bloques de `adt_00.bin` tienen
  referencias interiores desde `0x6400`; se conservan sus bytes originales tras el salto
  inicial de 8 B para no invalidar esos punteros.
- `spike-phase2.nds` SHA-1: `f4eccb036e7ee3e50cf91f32c2f213b917d960ad`; reporte:
  `out/ganbaride-full/phase2-report.json`.

## Fase 3 — Historia editada (`story_edited_en.md`) y build de los 25 ADT

- `tools/nds_translate/story_import.py`: parseo estricto de
  `out/story-review/story_edited_en.md` (`### P####` + una línea), validación 1:1 contra
  `story_pages.jsonl`, chequeo de glifos contra `adv_font.bin`, paginación/compilación de
  las 4 884 páginas y escritura atómica del override versionable
  `data/ganbaride/story-edited.jsonl` + `story-edited-meta.json` (con backup si cambia; no
  toca `translations*.jsonl`).
- Clave primaria del override: `(member, offset)`, resolviendo las 87 variantes editoriales
  del mismo texto japonés en bloques distintos.
- `tools/nds_translate/story_build.py`: compila y aplica `0x0003` a `adt_pg.bin` y
  `adt_00.bin`…`adt_23.bin` completos sobre `out/ganbaride-full/ganbaride.en.nds`, con
  LZS roundtrip verificado y sin `ndspy.saveToFile`.
- Bloque impuro único: `P3398` en `adt_11.bin@0x9f54..0xa044` (speaker 1), con prefijo de
  opcodes `0x6300`, `0x6302`, `0x6206`, `0x6303` antes de los textos. Se preserva ese
  prefijo byte a byte y se recompila el cuerpo de diálogo (`preserve_prefix`); el reporte
  lo registra en `mixed_blocks`.
- Resultado: 4 884 bloques compilados, 12 277 pantallas, 21 940 líneas, 17 bloques con
  targets interiores preservados, 0 overflows, 0 glifos faltantes. Con el pool clásico al
  final del miembro, los 25 `adt_*.bin` sumaban 2 344 948 bytes y `adt_00.bin` 635 252 B;
  ese build (`85f684…`) quedaba en pantalla negra al salir del prólogo en melonDS por el
  tamaño del miembro/PAZ/ADD.
- Corrección (2026-12-19): `patch_adt_with_trampolines(..., reclaim=True)` empaqueta el
  código compilado dentro de los bytes muertos de cada bloque (best-fit decreasing) y
  `add.replace_member_compact` recompacta el ADD en lugar de duplicar el miembro viejo.
  Los 25 miembros suman **1 656 396 bytes** (`adt_00.bin`: 454 652 B, PAZ 241 904 B, ADD
  653 160 B) y el ROM final `out/ganbaride-full/ganbaride-story.nds` tiene SHA-1
  `f6e4c3307050649c77d2d50fd5ad75c1dd78dbe4` (134 217 728 bytes); reporte en
  `out/ganbaride-full/story-build-report.json`.

### Release integration (`translate.py`)

- `story_import write` now stores block layout metadata in each override entry (`block_end`,
  `pure`, `prefix`, `preserve_interior`) and per-member block counts in
  `story-edited-meta.json` (`member_blocks`). `block_layout()` in `adt_paginate.py` derives
  this from the real ROM and still validates edited text, offsets and glyph coverage.
- `translate.py` (stdlib only, no `ndspy`) applies the story override in memory after the
  text and texture patches: it compiles each block, preserves the mixed-block prefix,
  reuses dead block bytes + appends overflow for `0x0003` trampolines, compacts the ADD,
  recompresses the PAZ with LZS roundtrip verification and relocates grown PAZs into free
  space after the highest FAT end. It prints `Story: 4884 blocks in 25 members` and adds
  story errors to `--strict`.
- Rebuilding from the original ROM with `python translate.py "<rom>.nds" --strict` now
  produces a ROM byte-identical to `ganbaride-story.nds` (SHA-1
  `f6e4c3307050649c77d2d50fd5ad75c1dd78dbe4`). Suite: 121 tests passing.
- Verificado en melonDS 1.1: prólogo completo y transición al mapa/escenas de `adt_00`
  (DOLL, Deliciosso) sin la pantalla negra; falta la pasada manual completa del usuario.

## Font and encoding

The story font table (`adv_font.bin`, inside `adv_cmn0.paz` / `adv_cmn1.paz`) lists the
supported characters in a 32x16 table; `adv_font.tex` is a 4bpp 512x256 linear atlas with
16x16 glyphs and palette-first colour banks (each glyph nibble is a shade level: 0
background, 1 dark outline/edge, 12/13 antialias, 15 fill). The device spike confirmed the
renderer accepts **1-byte ASCII codes** when the font table holds a little-endian entry
`[ascii, 0x00]` for that code.

- Story dialogue is compiled to those 1-byte ASCII codes: the bundled font patch adds 85
  supported ASCII glyphs (within printable `0x20`–`0x7E`) in freed kanji slots with curated
  16x16 lowercase bitmaps (`lowercase_glyphs.py` + `shade_clean`). The 4,884 story blocks use
  only that supported set (0 missing glyphs).
- The original full-width glyphs remain available for the legacy `patches.json` records:
  `ＡＢＣ…Ｚ`, `０１２…９`, `＋−＆！”？．，（）／` and recycled punctuation `’`, `：`, `；`,
  `％`, `＠`, `＃`, `＝`, `～`.
- The renderer advances 16 px per cell (1-byte and full-width alike); visible limits are
  **15 cells per line** and **2 lines per screen** (`MAX_CELLS_PER_LINE=15`,
  `MAX_LINES_PER_SCREEN=2`).
- Space uses the font patch's blank `U+3000` slot.

## Evidence

- `adt_pg.bin` (prologue): 99 valid records; the text reads as continuous dialogue
  (`ここは西京シティ、` → `ショッピングセンター` → …).
- `adt_00.bin`: 4,292 valid records out of 13,100 marker hits; the rest is binary/opcodes.
- Full extraction: 15,648 `marker+nul` copies in 24 members, 9,834 unique strings.

## Injection

- Only the text range (`file_offset`, `byte_len`) is replaced.
- The marker and the `0x00` terminator stay intact.
- Shorter translations are padded with `0x20`; longer ones fail in strict mode.
- The injector verifies the marker before writing (`Marker mismatch`).

## Extraction

```powershell
python -m tools.nds_translate ganbaride-extract "<rom>.nds" --out out/ganbaride-full
python -m tools.nds_translate ganbaride-coverage `
  --manifest out/ganbaride-full/manifest.json `
  --translations data/ganbaride/translations-full.jsonl `
  --out out/ganbaride-full/coverage.json
```
