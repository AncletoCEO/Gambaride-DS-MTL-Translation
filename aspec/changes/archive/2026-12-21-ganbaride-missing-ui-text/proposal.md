# Proposal: Traducción de UI faltante (load/save, stats, HUD y rótulos)

## Problem

La ROM en inglés todavía muestra japonés en pantallas visibles de la interfaz:

- Pantallas de ayuda de selección de datos/modos (`yttl1.paz/story_scr4..9.scr`) y de escaneo de
  energía Rider (`adv_cmn0/1.paz/story_scr11.scr`). El texto vive en tilemaps `.scr` que usan
  glifos japoneses de `story_scr0.char`, por lo que no fue cubierto por los parches de texturas.
- Pantalla de stats del jugador (`story_spr0.char`, con copias idénticas en `yttl1`, `adv_cmn0` y
  `adv_cmn1`): rótulos `カレンダー カード`, `タイプ`, `なまえ`, `コウゲキ`, `スタミナ`,
  `ボウギョ`, `コスト`, `ヒッサツ`, `つぎのレベル` y `ライト`.
- HUD y mensajes de batalla en `btl_MAIN.paz`: `strategy.char` (etiquetas de táctica y botones),
  `vs_font.char` (etiquetas de stats), `menu_lump.char` y `vs2p_info0.char` (mensajes de espera /
  desconexión).
- Errores de guardado/carga en `backup.paz/backup.tex`.
- Texto japonés en `fk_photo.paz/story_photo0.tex` (botón de escaneo/energía).
- Rótulos de título (`yttl1.paz/ttl_logo0.tex` y `title_under1.char`) y etiquetas de nombre de
  rider (`ent_*_NL.tex`, `stt_*_bst.tex`) que permanecen en japonés.

El reporte previo de "73 patches" no cubría estos assets, por lo que la entrega no puede
considerarse completa hasta traducirlos y documentar los que no sean editables.

## Proposed change

1. Añadir un editor de tilemaps `.scr` de historia que reescriba las líneas en inglés usando
   glifos ASCII propios en la zona de glifos de `story_scr0.char` (tiles >= 512), preservando los
   tiles de fondo/UI (< 512) y las copias idénticas del atlas en `adv_cmn0`/`adv_cmn1`.
2. Añadir editores in-place para `story_spr0.char`, `strategy.char`, `vs_font.char`,
   `menu_lump.char`, `vs2p_info0.char`, `backup.tex` y `story_photo0.tex`.
3. Evaluar y traducir los rótulos de título y las etiquetas de nombre de rider (`ent_*`/`stt_*`);
   si algún asset no es visualmente editable, documentarlo como limitación explícita.
4. Integrar todos los editores en `build_texture_patches`, regenerar
   `data/ganbaride/texture-patches.json`, reconstruir la ROM y actualizar reportes/tests.

## Scope

**In scope**

- `yttl1.paz`: `story_scr4.scr`, `story_scr5.scr`, `story_scr6.scr`, `story_scr7.scr`,
  `story_scr8.scr`, `story_scr9.scr`, `story_spr0.char`, `story_scr0.char` (fuente de glifos).
- `adv_cmn0.paz` / `adv_cmn1.paz`: `story_scr11.scr`, copias de `story_scr0.char` y
  `story_spr0.char`.
- `btl_MAIN.paz`: `strategy.char`, `vs_font.char`, `menu_lump.char`, `vs2p_info0.char`.
- `backup.paz`: `backup.tex`.
- `fk_photo.paz`: `story_photo0.tex`.
- `yttl1.paz`: `title_under1.char`, `ttl_logo0.tex` (rótulos de título).
- Revisión de `ent_*_NL.tex` / `stt_*_bst.tex` para etiquetas de nombres de rider.
- `data/ganbaride/texture-patches.json`, ROM reconstruida, documentación y tests.

**Out of scope**

- Arte de cartas, retratos, efectos de batalla, logos de terceros (`yttl2.paz`).
- Textos de historia/cartas ya traducidos en `patches.json`/`translations.jsonl`.
- Repacking de modelos o cambios de formato no necesarios para reemplazar texto in-place.
- Pasada editorial/emulador de QA que no pueda automatizarse sin emulador.

## Risks

- **Tamaño/layout de líneas inglesas en `.scr`**: las celdas de glifo son de 16x16 y caben ~15
  caracteres por línea; mitigación: usar líneas cortas, centrar/maquetar con margen y validar el
  render con el mismo `render_scr`.
- **Solapamiento de glifos compartidos**: `story_scr0.char` es compartido por varias pantallas;
  mitigación: reescribir todas las pantallas de texto que lo usan y verificar que los fondos solo
  referencian tiles < 512.
- **Paletas/colores de HUD**: `btl_MAIN` usa gradientes y contornos; mitigación: conservar índices
  de paleta y usar color/contorno equivalentes, verificando previews antes de generar patches.
- **Etiquetas de nombres (`ent_*`/`stt_*`)**: son muchas y con estilos propios; mitigación:
  inventariar primero, traducir con mapa de nombres y dejar documentado cualquier asset no
  resuelto sin marcarlo como completo.

## Decisiones

- `ganbaride/story-scr-ascii-glyphs`: reescribir los tilemaps `.scr` de historia y colocar glifos
  ASCII en la zona de glifos (tiles >= 512) de `story_scr0.char` | Descartado: editar glifos
  japoneses in-place o expandir el formato `.scr` | Por qué: los fondos solo usan tiles < 512, hay
  128 celdas de glifo disponibles y todas las pantallas de texto se traducen juntas | Refs:
  `yttl1.paz/story_scr4..9.scr`, `adv_cmn0/1.paz/story_scr11.scr`, análisis de tiles | Estado:
  propuesta.
- `ganbaride/ui-in-place-edits`: mantener ediciones in-place del bloque de textura y volcarlas como
  byte diffs en `texture-patches.json` | Descartado: recomprimir/reemplazar texturas completas |
  Por qué: conserva tamaño, paleta y el pipeline de build existente | Refs:
  `tools/nds_translate/menu_edit.py` | Estado: propuesta.
