# Tasks: Ganbaride translation review and menu graphics

## Fase 0 — Preparación

- [ ] Congelar la ROM de trabajo y el SHA-1 del build actual.
- [ ] Catalogar las pantallas de menú con sus assets y celdas (`docs/ui-catalog.md`).
- [ ] Confirmar el decode de las texturas que se van a redibujar (`menu_card.tex`,
      `menu_card2.tex`, `button3D.tex`, `info_back.tex`, `mes_scan.tex`, `mes_trade.tex`,
      `err_connect.tex`).

## Fase 1 — Revisión de la historia

- [ ] Volcar el prólogo y las primeras escenas con la traducción actual por página.
- [ ] Reescribir las páginas con contexto de la wiki (nombres, trama, tono).
- [ ] Mejorar el word-wrap: no partir palabras si una línea posterior las admite; abreviaturas
      para líneas de 3-4 caracteres.
- [ ] Pasada de consistencia contra `docs/glossary-en.md`.
- [ ] Regenerar la ROM y verificar el prólogo completo en emulador.

## Fase 2 — Menús gráficos

- [ ] Implementar `stamp_text(texture, text, x, y, color)` con `font.py`.
- [ ] Traducir el atlas de palabras (`menu_card.tex`) con las etiquetas oficiales.
- [ ] Traducir las pantallas de instrucciones (`button3D.tex`, `info_back.tex`).
- [ ] Traducir `mes_scan.tex`, `mes_trade.tex` y `err_connect.tex`.
- [ ] Reinsertar cada textura y validar el roundtrip ADD/LZS.
- [ ] Pasada visual por pantalla en emulador con capturas.

## Fase 3 — QA y cierre

- [ ] Reporte de cobertura y de bytes por textura.
- [ ] Checklist de emulador: data select, menú principal, card binder, card viewer, instrucciones,
      prólogo y dos escenas.
- [ ] Actualizar `README.md`, `docs/per-game-notes.md` y `docs/workflow.md`.
- [ ] Commit y push; archivar el change cuando el usuario valide.
