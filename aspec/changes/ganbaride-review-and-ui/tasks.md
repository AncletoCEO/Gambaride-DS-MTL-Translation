# Tasks: Ganbaride translation review and menu graphics

## Fase 0 — Preparación

- [x] Congelar la ROM de trabajo y el SHA-1 del build actual (`docs/rom-support.md`).
- [x] Catalogar las pantallas de menú con sus assets y celdas (`docs/ui-catalog.md` y análisis de
      componentes de `menu_card.tex`).
- [x] Confirmar el decode de las texturas a redibujar (`menu_card.tex`, `menu_card2.tex`,
      `button3D.tex`, `info_back.tex`, `mes_scan.tex`, `mes_trade.tex`, `err_connect.tex`).

## Fase 1 — Revisión de la historia

- [ ] Volcar el prólogo y las primeras escenas con la traducción actual por página.
- [ ] Reescribir las páginas con contexto de la wiki (nombres, trama, tono).
- [ ] Mejorar el word-wrap: no partir palabras si una línea posterior las admite; abreviaturas
      para líneas de 3-4 caracteres.
- [ ] Pasada de consistencia contra `docs/glossary-en.md`.
- [ ] Regenerar la ROM y verificar el prólogo completo en emulador.

## Fase 2 — Menús gráficos

- [x] Implementar `stamp_text(texture, text, x, y, color)` con `font.py` y los helpers de píxel en
      `tex.py`.
- [x] Primera pasada del atlas de palabras (`menu_card.tex`): CARD, EDIT, TRADE SELECT, BINDER,
      FAVES, OTHER, SET1 CARDS, SET 2 3 4 5 6, ALL CARDS, TOY CARDS (10 etiquetas, 5.635 bytes
      parcheados; patch en `data/ganbaride/texture-patches.json`).
- [ ] Traducir las etiquetas restantes de `menu_card.tex` (ジャンボカード, しんちゃく, おくる,
      こうかん, はずす, けってい, とろく, カードビュワー y filas de fuente chica).
- [x] Traducir `button3D.tex` (ambas copias en `fk_gm_m2d1/2.paz`) con 2 líneas de 16px centradas.
- [ ] Traducir `info_back.tex` (sin texto visible en la textura: solo fondo).
- [x] Traducir `mes_trade.tex` (7 mensajes principales; quedan fragmentos dinámicos y `mes_scan.tex`).
- [ ] Resolver el formato de `mes_scan.tex` (decodifica como ruido) y `err_connect.tex`.
- [x] Reinsertar la textura y validar el roundtrip ADD/LZS (5.635 bytes verificados en la ROM
      final).
- [x] Renderizar el catálogo de pantallas `.scr` + `.char` con `ganbaride-scr-dump` (13 pantallas
      en `out/ui-scr`); el resto se omite hasta resolver sus dimensiones/paleta.
- [ ] Traducir las pantallas `.scr` con texto y las texturas `.tex` restantes.
- [ ] Pasada visual por pantalla en emulador con capturas.

## Fase 3 — QA y cierre

- [ ] Reporte de cobertura y de bytes por textura.
- [ ] Checklist de emulador: data select, menú principal, card binder, card viewer, instrucciones,
      prólogo y dos escenas.
- [ ] Actualizar `README.md`, `docs/per-game-notes.md` y `docs/workflow.md`.
- [ ] Commit y push; archivar el change cuando el usuario valide.
