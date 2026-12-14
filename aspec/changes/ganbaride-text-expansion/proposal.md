# Proposal: Expand story-text capacity (Ganbaride)

## Problem

The story renderer prints one `adt_*` record per line. Each record is an inline
`60 FE FE <Shift-JIS text> 00` sequence inside the script stream, and the byte budget is fixed by
the original Japanese text length (many lines allow only 3-4 full-width characters). The current
build word-wraps English into those budgets, so lines are still truncated and terse.

Other fan translations solve this by patching the game to accept longer text. This change
investigates and implements that capacity expansion so the script reads naturally.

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

## Scope

**In scope**

- Script VM analysis and a verified expansion test.
- A repacker for `adt_*` members with variable text length.
- Translation regeneration with the expanded budgets and QA in emulator.

**Out of scope**

- Rewriting the game engine or adding new opcodes.
- UI textures (handled by `ganbaride-review-and-ui`).
- Audio or graphics outside the text system.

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
