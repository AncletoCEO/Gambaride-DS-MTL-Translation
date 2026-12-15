# Tasks: Expand story-text capacity (Ganbaride)

> No delta specs: this change is discovery-driven and its behavior depends on the script VM
> findings; it will produce format documentation and a repacker instead of new specified behavior.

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
- [ ] Inspect `fonts.NFTR` (`CMAP`/glyph sections) to check whether it contains ASCII lowercase
      glyphs; dump `a`–`z` bitmaps and compare with `adv_font.tex` cell style.
- [ ] If NFTR has no usable lowercase, draw an 8x16 pixel font matching the atlas style.
- [ ] Pick unused/rare glyph slots in `adv_font.bin` (32x16 grid) and replace them with full-width
      lowercase `ａ`–`ｚ` (plus any missing punctuation), copying the bitmaps into `adv_font.tex`.
- [ ] Patch `adv_font.bin` to the new table, rebuild the ADD/LZS, and test in the emulator that
      `Hello World` renders with real lowercase.
- [ ] Update `textfmt.to_fullwidth` to map `a`–`z` to `ａ`–`ｚ` instead of uppercasing.
- [ ] Re-run the story/UI translations preserving original case.

## Phase 3 — Translation with real budgets

- [ ] Regenerate the page translations without the per-line squeeze; enforce the renderer's
      characters-per-line limit.
- [ ] Editorial pass over prologue and two scenes.
- [ ] Emulator QA; document remaining limits (box width, memory).

## Fallback (only if expansion fails)

- [ ] Add ASCII glyphs to `adv_font` (replace unused slots, draw Latin glyphs) for 1-byte text.
- [ ] Re-run the pipeline with ASCII budgets.

## Close

- [ ] Update `README.md`, `docs/workflow.md`, `docs/per-game-notes.md`.
- [ ] Commit and push; archive with the user's validation.
