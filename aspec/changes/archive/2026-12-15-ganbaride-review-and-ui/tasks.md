# Tasks: Ganbaride translation review and menu graphics

## Fase 0 — Preparación

- [x] Congelar la ROM de trabajo y el SHA-1 del build actual (`docs/rom-support.md`).
- [x] Catalogar las pantallas de menú con sus assets y celdas (`docs/ui-catalog.md` y análisis de
      componentes de `menu_card.tex`).
- [x] Confirmar el decode de las texturas a redibujar (`menu_card.tex`, `menu_card2.tex`,
      `button3D.tex`, `info_back.tex`, `mes_scan.tex`, `mes_trade.tex`, `err_connect.tex`).
      Corregido: `menu_card2`/`mes_scan`/`button3D`/`err_connect` son 4bpp bancadas
      (256x256 / 256x64), no 8bpp; `parse()` deriva la altura de `pixel_size * 2 / 256`.

## Fase 1 — Revisión de la historia

- [ ] Volcar el prólogo y las primeras escenas con la traducción actual por página.
- [ ] Reescribir las páginas con contexto de la wiki (nombres, trama, tono).
- [ ] Mejorar el word-wrap: no partir palabras si una línea posterior las admite; abreviaturas
      para líneas de 3-4 caracteres.
- [ ] Pasada de consistencia contra `docs/glossary-en.md`.
- [ ] Regenerar la ROM y verificar el prólogo completo en emulador.
- Nota: la pasada editorial de historia (50,420 copias / 13,652 únicas) sigue pendiente y se
  registra como seguimiento fuera de este archive.
  - `data/ganbaride/translations-full.jsonl` tiene 417 líneas en blanco (`　`) por el wrap de
    páginas y líneas truncadas a mitad de palabra (p. ej. id 0 `ここは` → `Ｈｅｒ`).
  - `out/ganbaride-full/mt_cache.json` contiene las traducciones por página (4811 grupos de
    `linefill.group_pages`), así que se puede regenerar offline con `ganbaride-line-fill`.
  - Causa parcial: colisiones de `tm_key` (la primera aparición de una frase fija la traducción
    de todas) y presupuestos totales de página insuficientes para el inglés; el wrapper actual
    descarta palabras sobrantes al final de la página (p. ej. intro de DOLL).
  - Revisar también `linefill._glossary_fix` (`Hades` → `Doctor Hades` puede duplicar
    "Doctor Doctor Hades").
  - El change `ganbaride-text-expansion` (repacker de streams `adt_*`) queda pendiente y es la
    vía para presupuestos más amplios sin truncar.

## Fase 2 — Menús gráficos

- [x] Implementar `stamp_text(texture, text, x, y, color)` con `font.py` y los helpers de píxel en
      `tex.py`.
- [x] Agregar `NitroFont` (`ds_font.paz/fonts.NFTR`, 12x16, ASCII con minúsculas + japonés) y
      renderizado mixto con fallback Pillow para cajas estrechas.
- [x] Primera pasada del atlas de palabras (`menu_card.tex`): CARD, EDIT, TRADE SELECT, BINDER,
      FAVES, OTHER, SET1 CARDS, SET 2 3 4 5 6, ALL CARDS, TOY CARDS (10 etiquetas, 5.635 bytes
      parcheados; patch en `data/ganbaride/texture-patches.json`).
- [x] `menu_card.tex` completado: traducidas todas las etiquetas grandes restantes
      (`HERO CARD`, `(SPECIAL)`, `JUMBO CARD`, `NEW`, `SEND`, `TRADE`, `DEL`, `OK`, `REG`) y las
      cabeceras por record `CARD EDIT` / `CARD SELECT` / `CARD TRADE` / `CARD SEND` (r55/r78 y la
      cabecera troceada r100–r103 en una tira de 56px). Traducidos también los 15 rótulos pequeños
      de 12px con `fonts.NFTR` (`NO.`, `ATK`, `DEF`, `HP`, `FIN`, `ELM`, `SPEC`, `RID`, `CRIT`,
      `SWAP`, `DEL`, `ALL`, `RAR.`, `MDL`, `REG`) conservando el color de cada rect. Se limpió el
      rótulo japonés no referenciado por `.spr3d` en (165,172,61x12); las tiras de glifos/kana
      inferiores (y216–250) son un atlas de fuente/iconos y se dejan intactas, igual que los logos
      `KAMENRIDE`/`COMPLETE`.
- [x] Traducir `button3D.tex` (ambas copias en `fk_gm_m2d1/2.paz`) en 4bpp 256x256: 4 líneas de
      instrucciones (`Play Match / Buy a Card / Purchase`, `Hard / Normal / Easy / Game`,
      `Difficulty / Set opponent strength!`, `Choose difficulty`). Corrige el parche 8bpp previo.
- [x] `info_back.tex`: verificada como fondo sin texto visible; no requiere edición.
- [x] Corregido `linefill._glossary_fix`: `Hades` ya no se convierte en `Doctor Doctor Hades`
      cuando el texto ya trae `Doctor Hades` (test añadido). La pasada editorial completa de
      `translations-full.jsonl` (417 líneas vacías y truncados) sigue pendiente.
- [x] Traducir `mes_trade.tex` completo (`ycard.paz`, 4bpp 256x128): las 8 filas de mensajes se
      reescribieron con `fonts.NFTR` y cadenas compartidas consistentes (`Faves:`/`Card `/
      `Trade ` prefixes, `ed!`/`ed?` suffix, `card deleted?`, `same card already!`, etc.). Como los
      sprites originales solapaban prefijos y tenían anchos japoneses, `edit_mes_trade_spr3d`
      reposiciona las coordenadas `x` de los quads de texto en `mes_trade.spr3d` para centrar cada
      mensaje inglés y eliminar huecos. Verificado componiendo los 16 records: no queda japonés.
- [x] Traducir `err_connect.tex` (4bpp 256x64): `One moment...` y
      `Lost connection to opponent!` (fondo inferior índice 8, texto 15).
- [x] `menu_card2.tex` (4bpp 256x256): traducidas `Card not owned` (y128-143), las etiquetas
      derechas `Owned` (y144-159), `Your Cards` (y160-175), `Rival's Cards` (y176-191), las dos
      frases de ayuda (`Charge in! Watch your foe! Guard up!` y
      `Blast the foe! Leave support to me!`, y192-223) y las etiquetas empaquetadas `みる`/`とじる`
      de y241-253 (x154-174 y x177-207) como `View`/`Close`. La mitad superior son dígitos/arte sin
      texto japonés.
- [x] Traducir `select3D.tex` (4bpp 256x256): título `Freeride Mode` y mensaje `Not enough GP!`
      (mismo estilo embossed del resto; fondo índices 0/1/2 casi negros).
- [x] `mmenu_under0.tex` (`yttl1.paz`): **formato corregido a 4bpp 256x512** con 16 bancos de
      paleta (antes se decodificaba mal como 8bpp 256x256; corregido en `tex.parse()` + test).
      Traducidos los 96 rects UV de `mmenu_under0.spr3d` más los textos no referenciados del
      atlas (`ERASE`, `CREATE`, `PLAYER`, `NAME/INPUT/SAVE`, `GP INCREASED!`, `COMPLETE`) y el
      botón `Ⓑ もどる` → `BACK` conservando el icono y su fondo. `mmenu_under1.tex` no mostró
      texto.
- [x] `CF_scanUP01.tex` (4bpp 256x256, `fk_cmpscan.paz`): traducidas las etiquetas principales
      `Stamina`/`Attack`/`Defense`/`Finisher` (x0-55, filas y20-79), `Minus`, los tokens
      `まい`/`あと`/`びょう` como `pcs`/`left`/`sec` y el título `Complete Scan Mode` (x2-183,
      y131-148, fuente grande). Dígitos y gráficos quedan igual. Verificado con los 76 rects
      únicos de `CF_scanUP01.spr3d`: no quedan fragmentos japoneses.
- [x] Parser `.spr3d` formalizado en `tools/nds_translate/spr3d.py` (`parse_spr3d`,
      `unique_rects`) con test sintético en `tests/test_spr3d.py`.
- [x] `mes_scan.tex` (4bpp 256x256): traducidos los 48 fragmentos de texto usando los
      rectángulos UV exactos de `mes_scan.spr3d` (51 rects únicos; se limpiaron además 2 textos
      no referenciados del atlas). Se conservan los gráficos (cajas grises, línea, START).
      Descubierto el formato `.spr3d`, que da las coordenadas UV de cada sprite
      (ver `docs/tex-format.md`).
- [x] `freeride_cardgetBG.tex` (8bpp 512x128, dos mitades en `fk_gm_m2d1/2.paz`): traducido el
      logo `カードでくじ` por un badge `CARD LOTTERY` en ambas mitades con `edit_freeride_cardget_bg`.
      El microtexto de ~4px dentro de la tarjeta es ilegible y se conserva como detalle gráfico.
- [x] `CF_text.tex`: verificada con el decode 8bpp correcto; ya está en inglés
      (`C:COMPLETE COMPLETE`), no requiere edición.
- [x] `chXX_01.tex`/`chXX_02.tex` y `tut_U*.tex`: verificadas como retratos/arte sin texto.
- [x] `spotname01.tex` (4bpp 256x256, `adv_cmn0/1.paz`): traducidos los rótulos de stats,
      palabras de lugar y etiquetas de recinto (`STAMINA`, `ATTACK`, `DEFENSE`, `FINISHER`, `ACTION`,
      `ACCEL FORM`, `SUBSTATION`, `JUNGLE`, `FLOODWAY`, `PARK`, `MIGHTY`, `STN`, `ALLEY`, `TOURNEY`,
      `SHOPPING`, `GAME`, `CENTER`, `TV`, `DELUSION`, `CORNER`, `OFFICE`, `PENGUIN`, `POWER`, `BIG AREA`,
      `ATTACK`), más las etiquetas inferiores `GROUND`, `SCHOOL`, `SEA PARK`, `TOY`, `SHOP` y
      `AMUSEMENT PARK`. Los solapamientos se resolvieron sin repack: `edit_spotname01_spr3d` reutiliza
      `STN` para `POWER STN` (r26), usa el `OFFICE` completo de 36px en r15/r24, separa `MIGHTY STN`
      (r23) y desplaza el sufijo vacío de r24; los fragmentos `GROUND`/`SHOP`/`AMUSEMENT PARK` se
      reparten por coordenadas de pantalla en las piezas del atlas. Se conserva el grid de kana
      12x12 (fuente para nombres); los 2 rótulos de 8px en y=96 (`r106`/`r109`) se mantienen como
      microtexto decorativo (ya no ilegibles en el atlas pero sin desligar del gráfico de iconos).
- [x] Teclado de entrada de nombres (`yttl0.paz`): traducida la fila de comandos de
      `key.char`/`key_blank.char` (`SMALL`, `CONFIRM`, `BACK`, `NEXT`) con `edit_keyboard_char`,
      conservando la rampa antialias de índices 1..7 (gris en `key.char`, azul en `key_blank.char`).
      Las filas de kana/ASCII se mantienen como layout de teclado de entrada; `key_bg.scr`/`key_bg.char`
      son fondo sin texto y `key_blank.scr` no requiere cambios de tilemap.
- [x] `story_map0.tex` (4bpp 256x256, `ads_00.paz`): traducidas todas las filas de texto (palabras
      de lugar, direcciones `UP/LOW/RGT/LEFT`, `FLOODWAY`, `SCHOOL`, `INN`, `JUNK`, `CENTER`,
      `LAB`, `POWER SUB`, `ITEM STORE`, etiquetas rosas de área `SAIKYO CITY`, `OFFICE AREA`,
      `MIDOURIN`, `MAIN ST`, `SUBURBS`, `4TH FL`, `HARBOR`, y rótulos pequeños de fondo blanco
      `ENJOY`, `DASH MODE SET`, `COMPLETE`). Se añadieron las palabras izquierdas que solo estaban
      dentro de los rects grandes r029/r046 (`CENTER`, `LAB`, `POWER SUB`). El solapamiento
      `r047/r048` se resolvió reubicando `r048` al hueco libre (204,92) vía `edit_story_map0_spr3d`
      (30x12, texto `SHOP`), dejando `r047` como `OFFICE`; las 6 copias en `ads_00..05.paz` se
      parchean igual. Verificado visualmente el atlas y records compuestos: sin japonés.
- [x] `name_font_3d.tex` (4bpp 256x256, `adv_cmn0.paz`): verificado que `name_font_3d.tex` y
      `name_font_2d.char` son el mismo atlas de fuente de nombres con 256 glifos 16x16 (kana +
      ASCII mayúsculas/minúsculas) y `name_font.bin` guarda sus métricas; no es texto plano y las
      letras ASCII ya están completas, así que se deja intacto.
- [x] Reinsertar las texturas y validar el roundtrip ADD/LZS (patches de fuente + button3D,
      mes_trade, menu_card, err_connect, menu_card2, select3D; ROM reconstruida con
      0 missing/overflows).
- [x] Renderizar el catálogo de pantallas `.scr` + `.char` con `ganbaride-scr-dump` (13 pantallas
      en `out/ui-scr`); corregido el decode: los `.char` con `flags=4` son **8bpp tiled 256xN**
      (antes se leían como 4bpp 512 de ancho y todas las pantallas salían con ruido). Ahora
      `menu_back1` muestra el logo de Ganbaride y `mmenu_upper0` el fondo morado; los tutoriales
      se renderizan con `tut_font0.char`.
- [x] Traducir las 26 pantallas de tutorial (`fk_tuto*/tut_D00..D62`, sin `tut_Dbg`) mediante
      `tools/nds_translate/tutorial_edit.py`: se reescribe el tilemap 32x32 usando los glifos ASCII
      del atlas `tut_font0.char` (15 columnas x 10 filas de glifos 16x16; números en banco 2 rosa,
      resto blanco). Texto inglés en mayúsculas por el set de glifos del juego.
- [x] Revisar las pantallas `.scr` sin `.char` homónimo: `story_scr*` (adv_cmn/yttl1) son fondos
      de cuadro de diálogo sin texto; `blank.scr` está vacío; `logo_scr.scr` muestra logos de
      Bandai/Natsume ya en inglés; `photo_rider.scr` es la pantalla de instrucciones del Model
      Viewer y se tradujo editando la textura completa `photo_UP.char` (4bpp tiled 256x256) con
      `edit_photo_up_char`: `MODEL VIEWER`, `SWITCH MOTION`, `ROTATE`, `BACK`, `VIEW RIDER`,
      `ZOOM IN`, `ZOOM OUT`, `SELECT UP/DOWN`, `MENU MODE CONTROLS VIEWER`.
- [x] `ver_title.scr` + `ver1..9_title.char`: traducidas las 9 portadas de versión; el logo
      japonés se sustituye por un panel en inglés (`KAMEN RIDER BATTLE / GANBARIDE / CARD BATTLE
      WAR / VER. N`) con `edit_ver_title_char`, cuantizado a la paleta 8bpp de cada `.char`.
      Verificado visualmente en las 9 tarjetas.
- [x] Traducir las texturas `.tex` restantes (`spotname01` con microtexto 8px decorativo pendiente,
      `story_map0` y `name_font_3d` verificados; `fk_tuto*` `tut_U*.tex` ya verificados como arte y
      teclado `key.char`/`key_blank.char` traducido en su fila de comandos).
- [ ] Pasada visual por pantalla en emulador con capturas (melonDS no instalado).

## Fase 3 — QA y cierre

- [x] Reporte de cobertura y de bytes por textura (la cobertura de strings está 100%; reporte de
      73 patches / 428,076 bytes en `docs/texture-report.md`).
- [ ] Checklist de emulador: data select, menú principal, card binder, card viewer, instrucciones,
      prólogo y dos escenas.
- [x] Actualizar `README.md`, `docs/per-game-notes.md` y `docs/workflow.md` con el estado de
      texturas, teclado, reporte de bytes y comandos de build.
- [x] Commit y push; archivar el change cuando el usuario valide (2026-12-15).
