# Tasks: Traducción de UI faltante (load/save, stats, HUD y rótulos)

## Fase 1 — Pantallas de ayuda de historia/load-save

- [x] Inventariar las líneas exactas y posiciones de glifos de `story_scr4..9.scr` (`yttl1.paz`)
      y `story_scr11.scr` (`adv_cmn0/1.paz`), y confirmar que los fondos usan tiles < 512.
- [x] Implementar un generador de glifos ASCII 16x16 para `story_scr0.char` (glifos de letras,
      dígitos y puntuación) usando la paleta/banco de texto existente y preservando tiles < 512.
- [x] Implementar el editor de tilemaps de historia para reescribir las líneas en inglés en
      `story_scr4..9` y `story_scr11`, conservando las copias idénticas en `yttl1`, `adv_cmn0` y
      `adv_cmn1`.
- [x] Generar previews con `render_scr` y verificar que no queda texto japonés ni glifos rotos.

## Fase 2 — Stats del jugador y pantalla de foto

- [x] Medir cajas y colores de todos los rótulos de `story_spr0.char`:
      `カレンダー カード`, `タイプ`, `なまえ`, `コウゲキ`, `スタミナ`, `ボウギョ`, `コスト`,
      `ヒッサツ`, `つぎのレベル` (dos variantes) y `ライト`.
- [x] Implementar el editor in-place de `story_spr0.char` para redibujar los rótulos en inglés,
      preservando el arte, las cajas, los dígitos, retratos y el tamaño del bloque.
- [x] Aplicar el editor a las copias idénticas de `story_spr0.char` en `yttl1`, `adv_cmn0` y
      `adv_cmn1` y verificar el preview.
- [x] Traducir el texto japonés del botón de `fk_photo.paz/story_photo0.tex` preservando la
      paleta/forma del botón.

## Fase 3 — HUD/menús de batalla y errores de respaldo

- [x] Traducir `btl_MAIN.paz/strategy.char`: etiquetas `ボタンを`, `れん!`, `きいろ`,
      `サクセンをきめろ！`, `スロットをとめろ！`, `メモリチェンジ`,
      `スペシャルスキャン`, `ひっさつわざ!!`, `ライダーひっさつ!`, `なにもしない`.
- [x] Traducir `btl_MAIN.paz/vs_font.char`: rótulos `タイリョク`, `コウゲキ`, `ボウギョ`,
      `ヒッサツ` (mantener dígitos, cajas y flechas).
- [x] Traducir `btl_MAIN.paz/menu_lump.char` y `btl_MAIN.paz/vs2p_info0.char` (mensajes de juego,
      espera y desconexión).
- [x] Traducir `backup.paz/backup.tex` (mensajes de error de guardado/carga) preservando las tres
      líneas y la paleta.

## Fase 4 — Rótulos de título y nombres de rider

- [x] Traducir `yttl1.paz/title_under1.char` (`カードバトル大戦!`) y evaluar/redibujar
      `yttl1.paz/ttl_logo0.tex` con un logo inglés legible.
- [x] Inventariar `ent_*_NL.tex` y `stt_*_bst.tex`; mapear códigos a nombres oficiales en inglés y
      documentar los que no tengan nombre/tamaño viable.
- [x] Traducir las etiquetas de nombre de rider editables y dejar registradas las limitaciones.

## Fase 5 — Integración, build y cierre

- [x] Integrar todos los editores en `build_texture_patches` (`tools/nds_translate/menu_edit.py`)
      sin duplicar patches para copias idénticas cuando corresponda.
- [x] Regenerar `data/ganbaride/texture-patches.json` con
      `python -m tools.nds_translate ganbaride-menu-build "<rom>.nds" --out data/ganbaride/texture-patches.json`.
- [x] Ejecutar `python -m pytest tests/` y corregir fallos.
- [x] Reconstruir la ROM con `python translate.py "<rom>.nds"` y verificar 0 missing / 0 overflows.
- [x] Copiar la ROM actualizada a OneDrive para prueba del usuario y verificar SHA-1.
- [x] Actualizar `docs/texture-report.md`, `docs/tex-format.md`, `README.md` y notas de workflow
      con los nuevos assets, cobertura y limitaciones.
- [x] Registrar en `tasks.md` cualquier verificación visual/emulador pendiente sin marcar como
      completa.

E2E no viable: el proyecto es una ROM de Nintendo DS sin comportamiento web ni herramienta E2E
declarada en `PRODUCT.md`/`.ancletorc`; la validación es build + pytest + previews de texturas.

## Pendiente de verificación visual

- Pasada en emulador de las pantallas `story_scr4..9/11`, `story_spr0.char`, HUD `btl_MAIN`,
  `backup.tex`, `story_photo0.tex`, título y etiquetas de nombre (`ent_*_NL`/`stt_*_bst`): los
  previews de textura y la ROM reconstruida están generados, pero no hay emulador disponible en
  esta sesión para capturar pantallas en juego.
- `fk_gm_*` (texturas `GM00/GM01`) y `dm_dan*` (`newVer*.tex`) se revisaron y se documentaron como
  arte/payload embebido sin capa de texto editable; no se modificaron.

