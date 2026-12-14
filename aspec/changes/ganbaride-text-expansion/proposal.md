# Proposal: Expand story-text capacity (Ganbaride)

## Problem

The story renderer prints one `adt_*` record per line. Each record is an inline
`60 FE FE <Shift-JIS text> 00` sequence inside the script stream, and the byte budget is fixed by
the original Japanese text length (many lines allow only 3-4 full-width characters). The current
build word-wraps English into those budgets, so lines are still truncated and terse.

The same font also has a **case limitation**: `adv_font.bin` only maps full-width **uppercase**
(`Ａ`–`Ｚ`), digits, kana and a limited kanji set. There are no lowercase glyphs (only `ｏ` and
`ｒ` appear as isolated entries), so every sentence is rendered in capitals, which reads badly.

Other fan translations solve these problems by patching the game. This change investigates and
implements both capacity expansion and mixed-case support.

## Proposed change

Discovery first, then the least invasive implementation that works:

1. **Map the script VM.** Catalog the bytes between records (`00`, `02`, `04`, `62 FE FE`,
   `63 FE FE`, `16 FE FE`, …) and determine whether the stream uses absolute offsets
   (jumps/pointers), relative control flow, or is executed linearly. Check whether the `u32`
   arguments after `0x62/0x63` are file offsets, resource IDs or RAM addresses.
2. **Expansion test.** Build a test ROM where a single prologue record is enlarged by 20-40 bytes
   (shifting the following stream) and confirm in the emulator that the scene keeps running. If it
   does, the stream is linear and expansion only needs a repacker.
3. **Repacker.** Add a tool that rewrites a whole `adt_*.bin` member with arbitrary line lengths,
   grows the ADD member (fixed offsets/sizes rebuilt, LZS recompressed) and patches any absolute
   references discovered in step 1. Text still ends with `00`; the script keeps its opcodes.
4. **Translation integration.** With room available, re-run the page translation without the
   per-line budget squeeze (natural sentences, no mid-word truncation), while keeping a safety
   maximum for rendering (characters per line as the box allows).
5. **Fallback option (only if the VM resists relocation):** add ASCII glyphs to `adv_font` so the
   encoder uses 1 byte per character instead of 2 (doubles effective capacity without changing
   record sizes). Requires replacing unused glyph slots and drawing the Latin glyphs into the
   atlas; evaluated only if expansion fails.
6. **Mixed case (font patch).** Extend `adv_font.bin`/`adv_font.tex` with lowercase glyphs:
   - source real lowercase bitmaps from the ROM's `fonts.NFTR` if it contains ASCII glyphs, or
     render an 8x16 pixel font matching the atlas style;
   - replace unused/rare glyph slots (the table includes a limited kanji set that is not needed
     once the script is translated) with `ａ`–`ｚ` and the missing ASCII punctuation;
   - keep the 32x16 glyph grid and the existing full-width uppercase mapping intact.
   The same font is used by the UI textures, so menus inherit the lowercase support.

## Scope

**In scope**

- Script VM analysis and a verified expansion test.
- A repacker for `adt_*` members with variable text length.
- Translation regeneration with the expanded budgets and QA in emulator.

**Out of scope**

- Rewriting the game engine or adding new opcodes.
- UI textures (handled by `ganbaride-review-and-ui`).
- Audio or graphics outside the text system.

## Limits (measured)

- **Glyph slots:** `adv_font.bin` has exactly 512 entries, matching the 256x256 atlas at 8x16
  cells (32 columns x 16 rows). There are no spare slots.
- **Current composition:** 80 hiragana, 83 katakana, 292 kanji, 10 digits, 26 full-width uppercase,
  2 lowercase (`ｏ`, `ｒ`) and 19 punctuation/other.
- **Freeable slots:** dropping kana and kanji (unused once the script is English) frees **455**
  slots. Full ASCII only needs 95 (or 26 lowercase + missing punctuation = ~41).
- **Code width (the real capacity limit):** every current code is 2-byte Shift-JIS. Reusing a
  freed slot with a 1-byte ASCII code would double text capacity (1 byte per character) without
  touching the script, but only if the renderer accepts 1-byte codes; this must be tested. If it
  requires 2-byte codes, lowercase works only as full-width `ａ`–`ｚ` (same capacity, mixed case
  solved).
- **Glyph size:** 8x16 pixels per cell; no scaling.
- **Text length:** still bounded by each inline record until the script repacker is implemented.

## Risks

| Risk | Mitigation |
|------|------------|
| The script uses absolute jumps/pointers into the stream. | Discovery maps every reference; the repacker patches them. If it cannot, fall back to the ASCII-font option. |
| Expanding members grows the `.paz` beyond its slot. | The patcher already relocates growing archives and updates the FAT; verify with the expansion test. |
| The text box renders a limited number of characters per line regardless of the record size. | Keep line lengths within the renderer limit and only expand within what the box shows (measure first). |
| ASLR / memory budget. | Keep the member size bounded; test on the real hardware/emulator. |
| Risk of corrupting the story VM. | Do not ship until a full playthrough of the prologue and one scene passes. |

## Decisions

- **memory_key:** `ganbaride/text-expansion-first`
  **Elección:** intentar la expansión del stream de script antes que el parche de fuente ASCII.
  **Descartado:** quedarse con el word-wrap dentro de los presupuestos originales.
  **Justificación:** el usuario pide texto natural; el word-wrap ya demostró que los presupuestos
  japoneses no alcanzan. La opción ASCII queda como fallback.
  **Refs:** transcripción de registros `adt_*`, build actual.
  **Estado:** propuesto

## Success criteria

- A test ROM with an expanded prologue line runs and reaches the next scene.
- The repacker rewrites at least one `adt_*` member with longer text and the game reads it.
- Prologue and one scene show coherent English without mid-word truncation.
- No regressions in menus or battles.
