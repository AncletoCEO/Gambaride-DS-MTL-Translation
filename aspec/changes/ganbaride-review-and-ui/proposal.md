# Proposal: Ganbaride translation review and menu graphics

## Problem

The current build already renders the story in English, but two problems remain:

1. **Translation quality.** Story pages are translated as a whole and word-wrapped into the
   original per-line byte budgets, which keeps the sentence order but still produces a machine
   draft: truncated words on short lines (some lines only allow 3-4 full-width characters),
   wrong names, and no editorial pass.
2. **Menus are still Japanese.** They are baked into `tex\0` textures, not stored as strings.

Context and official terminology are available:
- Ganbaride Wiki *Story Summary* (characters: Hiroto, Karen, Kenji, Sara, Seraph, Doctor Hades,
  Bug; story beats).
- Ganbaride Wiki *Menu Translations* (official English labels for every menu).
- `docs/glossary-en.md` already records both.

The tooling needed for menus is also ready: `tools/nds_translate/font.py` loads `adv_font.bin`
(512 glyphs, 32x16 grid of 8x16 cells) and `adv_font.tex`, and renders text with the game's own
font.

## Proposed change

- **Editorial review of the story** by scene, using the wiki summary as context. Rewrite the
  full-width pages (not per fragment), keep terminology consistent with the glossary and re-run
  the word-wrap so lines are not cut mid-word when a later line can hold the word.
- **Menu translation** with the game font:
  - catalog the labels of each UI texture (word atlas `menu_card.tex`, `button3D.tex`,
    `info_back.tex`, `mes_*`, `err_connect`, …) with their cells,
  - render the official English labels with `font.py` into the texture regions,
  - reinsert with `tex.replace_pixels` and recompress the ADD/LZS.
- **Review pass** over cards, names, fixed lines and story for consistency (names, Rider forms,
  stats like Tairyoku/Kougeki/Bougyo/Hissatsu).
- **QA**: in-game pass (emulator) over menus, prologue and at least two story scenes; coverage and
  byte-budget report.

## Scope

**In scope**

- Story text review and regeneration.
- Menu/UI texture translation for the main screens (data select, main menu, card binder, card
  viewer, instructions).
- Glossary and documentation updates.

**Out of scope**

- Logos, title screen art and other purely graphical branding.
- `.char`/`.scr` formats that are not needed by the main menus (documented only).
- Audio and voice.

## Risks

| Risk | Mitigation |
|------|------------|
| Line budgets are too small for natural English. | Terse editorial style, abbreviations, and move words to later lines instead of splitting them. |
| A fully redrawn menu does not match the original layout. | Cell catalog with exact rectangles; render with the game's font and validate visually per screen. |
| Palette/small-window assets are not decodable yet. | Only redraw assets whose decode is verified; document the rest. |
| Translation names drift from the wiki. | Glossary-driven post-processing and a consistency pass. |

## Decisiones

- **memory_key:** `ganbaride/menu-text-render`
  **Elección:** redibujar las etiquetas de menú con los glifos originales (`adv_font`) sobre la textura.
  **Descartado:** reemplazar texturas por imágenes externas o dejar los menús en japonés.
  **Justificación:** el renderer ya funciona (`font.py`) y conserva el aspecto original; las
  etiquetas inglesas oficiales están en la wiki.
  **Refs:** `tools/nds_translate/font.py`, Ganbaride Wiki *Menu Translations*.
  **Estado:** propuesto

- **memory_key:** `ganbaride/story-review-source`
  **Elección:** usar el *Story Summary* y el glosario de la wiki como contexto de revisión.
  **Descartado:** traducir fragmento a fragmento sin contexto.
  **Justificación:** el modo historia sigue una trama con personajes fijos; el contexto evita
  nombres y términos incoherentes.
  **Refs:** `docs/glossary-en.md`, Ganbaride Wiki *Story Summary*.
  **Estado:** propuesto

## Success criteria

- Prologue and at least two story scenes read as coherent English with consistent names.
- Main menu, data select, card binder, card viewer and instructions are in English.
- Emulator pass with screenshots of each translated screen.
- Coverage report with 0 missing/overflow and no Japanese strings left in the covered areas.
