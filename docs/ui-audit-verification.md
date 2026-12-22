# Auditoría técnica independiente — Verificación Fases A (P0) y B (P1)

> Fecha: 2026-12-16  
> Repositorio auditado: `C:\repos\gambaride translation`  
> Base verificada: `data/ganbaride/texture-patches.json` (264 parches / 899,464 bytes), `out/ganbaride-full/ganbaride.en.nds` y `C:\Users\tendo\OneDrive\barkley\Gambaride-DS-EN.nds` (SHA-1 `eefce962f28651bc6afe90d5513b27ae07c31592`), ROM JP original `5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds` (SHA-1 `029acbe552a0354d7f7ee5778524f444813d6766`), previews en `out/validation/` (253 tríos / 759 PNGs), `python -m pytest tests/` (`69 passed`).

---

## Veredicto general: **RECHAZADO**

- **Fase A (P0) — Aprobada:** el pipeline en `translate.py`, el decodificador de geometría NDS real en `tools/nds_translate/tex.py` y las 3 correcciones P0 (`edit_rider_bst`, `edit_ttl_logo0`, `edit_freeride_cardget_bg`) están sólidamente implementados y verificados contra la ROM original y la ROM final (`264/264` parches aplicados, SHA-1 idéntico en `out/` y OneDrive, `69 passed`).
- **Fase B (P1) — Rechazada:** la verificación cruzada de las texturas editadas contra las tablas reales de UV/OAM (`.spr3d`, `.spr2d`, `.nsbmd`) de la ROM original y los previews de `out/validation/` demostró **7 defectos críticos en pantalla** (destrucción de dígitos/iconos, texto japonés residual referenciado, recortes de quads y un quad reubicado apuntando a relleno punteado) más múltiples hallazgos medios, bajos y de documentación.

---

## Tabla de hallazgos

| Sev. | Archivo / Línea | Evidencia verificada | Corrección concreta |
|---|---|---|---|
| **Crítico** | `tools/nds_translate/menu_edit.py:1873-1920` (`select2D.char`) | En `fk_gm_m2d.paz/select2D.spr2d`, `rec 31..38` recortan los dígitos individuales `1..9` en `atlas=(112..247, 192)` (`16x16`), `rec 0` usa `(224, 0, 32x16)` y `(64..128, 208)`, `rec 39` usa `(128..255, 208)` (`かどうまち`/`かどうちゅう`), y `rec 30` recorta `(88, 112, 32x8)`. `edit_select2d_char` borró los dígitos `1..9` y los fragmentos de estado escribiendo 2 oraciones a todo lo ancho (`CARDS FROM SETS 1-9`, `THIS GAME HAS ALL 9 SETS!`), desplazó `B BACK` 12px a la izquierda de `x=224`, centró `GAME TITLE` en `64..120` (recortado a `ITLE`) y tradujo mal `9だんです`/`ゲームバトル` como `9 TITLES`/`GAME TITLE`. | Reescribir `edit_select2d_char` respetando cada celda OAM de `select2D.spr2d`: preservar intactos los dígitos `1..9` en `x=112..247, y=192`, traducir cada bloque de `rec 0`/`30`/`39` dentro de sus rectángulos exactos (o parchear `select2D.spr2d`), alinear `BACK` en `x=224..255` y corregir `9だんです` (`IS SET 9`) y `ゲームバトル` (`GAME BATTLE`). |
| **Crítico** | `tools/nds_translate/menu_edit.py:32, 1150-1153` (`menu_card.tex`) | `MENU_CARD_LABELS` define `(0, 96, 100, 16, "ALL CARDS")`, que borra `x=0..99` y **elimina por completo los 3 iconos de atributo `力`/`技`/`速`** usados por `menu_card.spr3d` (`rec 44: 72,100,8x12`; `rec 46: 80,100,10x12`; `rec 48: 91,100,9x12`). Además, `rec 0` (`u=0..20` + `u=32..72`) omite `x=20..31` (cortando `ALL CARDS` en `AL CARDS`), y al quitar `(100,100,36,12)` quedó **`スペシャル` (`rec 50`) sin traducir** en japonés. | Limitar el borrado/dibujo de `ALL CARDS` a `(0, 96, 20, 16)` (`ALL`) + `(32, 96, 40, 16)` (`CARDS`), restaurar intactos `x=72..99, y=96..111` (iconos `力/技/速`), y volver a traducir `(100, 100, 36, 12)` como `SPEC`. Ampliar `MENU_CARD_CLEAR_RECTS[0]` a `(157, 172, 69, 12)` para limpiar el trazo residual de 1px en `x=163`. |
| **Crítico** | `tools/nds_translate/menu_edit.py:142-169, 650-658` (`menu_card2.tex`) | En `menu_card2.spr3d`, `rec 95/96` recortan `u=160, v=240, w=32, h=16`. `edit_menu_card2` dibuja `VIEW` en `(154, 240, 22, 16)` y `CLOSE` en `(178, 240, 32, 16)`, por lo que `rec 95/96` (`x=160..192`) renderiza **`IEW CL`**. Además, en la columna derecha sigue sin traducir **`ミル` en rojo** en `(204, 60, 20, 12)` (verificado en `out/validation/ycard.paz__menu_card2.tex_compare.png`). | Alinear los botones de `y=240` a los quads reales (`u=160, w=32` para `rec 95/96`, verificando qué quad o código en `ycard.bin` usa `とじる` antes de ubicar `CLOSE`), y traducir/limpiar `ミル` en `(204, 60, 20, 12)` (`VIEW`). |
| **Crítico** | `tools/nds_translate/menu_edit.py:352-400, 919-939` (`story_map0.tex` + `.spr3d`) | 1) `edit_story_map0_spr3d` redirige `rec 5` y `rec 105` a `(u=204, v=92, w=30, h=12)` esperando `"SHOP"`, pero `STORY_MAP0_RECTS` **nunca escribe nada ahí**: esa zona conserva 90px del patrón de puntos blancos (`:::::`), mostrando `POWER` + puntos. 2) Queda **`キタ` ("NORTH") sin traducir** en `(64, 116, 20, 12)`. 3) Siguen mal traducidos: `(16,104)` `パーク`→`SOGO` (forma `MARINE SOGO` en `rec 5`), `(16,140)` `センセイ`→`CENTER`, `(92,140)` `ベンゴシ`→`PENGUIN`, `(76,152)` `ジョーナンジョシ`→`SHOPPING`, `(168,140)` `ビッグアリーナ`→`BIG AREA`, `(144,192)` `ジュウタクガイ`→`MIDOURIN`, `(52,204)` `コウガイ`→`RESIDENTIAL`. | Añadir `(204, 92, 30, 12, "PLANT")` o `"STN"` (era `ハツデン`+`ショ` = Power Plant) a `STORY_MAP0_RECTS`; añadir `(64, 116, 20, 12, "NORTH")`; corregir `PARK`, `SENSEI`, `LAWYER`, `JONAN`, `BIG ARENA`, `RESIDENTIAL` (`144,192`) y `SUBURBS` (`52,204`). |
| **Crítico** | `tools/nds_translate/menu_edit.py:1939-1962` (`photoview.tex`) | `photoview.spr3d` `rec 0` usa `(56, 32, 32, 16)` (`もどる`), `(88, 32, 64, 16)` (`スライドショー`) y `(152, 32, 16, 16)` (**icono circular púrpura**). `edit_photoview` dibuja `BACK` en `(56, 30, 42, 18)` (se corta en `x=88` e invade `SLIDESHOW`) y `SLIDESHOW` en `(98, 30, 68, 18)` (se corta en `x=152` y **borra el icono púrpura de `152..167`** dejando la cola de la `W` encima). | Ajustar estrictamente a los quads de `photoview.spr3d`: `VIEW` en `(32, 32, 24, 16)`, `BACK` en `(56, 32, 32, 16)`, `SLIDESHOW` en `(88, 32, 64, 16)` — dejando intacto `(152, 32, 16, 16)`. |
| **Crítico** | `tools/nds_translate/menu_edit.py:1989-2008` (`sc040_09_00.tex` y `sc040_09_02.tex`) | En `btl_MAIN.paz/sc040_09_00.nsbmd`, `shp[23]` mapea el rótulo `チームタイリョク` exactamente a **`U=[0.0..48.0], V=[56.0..64.0]`** (48×8px). `edit_sc040_09_00` dibuja `TEAM STAMINA` a lo largo de `x=2..94` (92px), por lo que en juego se **recortará a `"TEAM ST"`**. De forma análoga, `sc040_09_02.tex` dibuja `RIDE POWER +` en `x=169..246` (~78px) sobre un original de ~48px (`168..215`), con alto riesgo de recorte y rozando barras/dígitos en `y=15..23`. | Ajustar el texto de `sc040_09_00.tex` dentro de `48x8` (p. ej. `TEAM HP`) o ensanchar el UV/geometría de `shp[23]` en `sc040_09_00.nsbmd`; verificar el ancho UV real de `sc040_09_02.tex` (`RIDE PWR +` / `RP +` en `<=48px` si el UV es 48px) y dar 1px de margen vertical. |
| **Crítico** | `tools/nds_translate/menu_edit.py:1351-1352` (`story_spr0.char`) | En `yttl1.paz/story_spr0.spr2d` `rec 0`, `(192..215, 0)` (`ダイ`) y `(216..239, 0)` (`ダン`) son **dos sprites separados** ubicados a 100px de distancia en pantalla (`screen=(-116, 28)` y `screen=(-16, 22)`). `edit_story_spr0` dibuja `SET` en `(191, 0, 50, 19)` partiendo la palabra por `x=216` (`SE` en un lado, `T` en otro) y tocando `STAMINA` (`143..190`). | Dibujar `SET` íntegramente dentro de `(192, 0, 24, 16)` (con padding izquierdo respecto a `STAMINA`) y limpiar `(216, 0, 24, 16)` a `0`. |
| **Medio** | `tools/nds_translate/menu_edit.py:307-336` (`spotname01.tex`) | Queda texto japonés **referenciado por `spotname01.spr3d`** (`rec 106: u=0, v=96, w=68, h=8`): `サイクロンジョーカーエクストリームライジングアルティメッ` en `y=92..103, x=0..120`. Además persisten malas traducciones (`ベンゴシ`→`PENGUIN`, `ジョーナンジョシ`→`SHOPPING`, `ビッグアリーナ`→`BIG AREA`, `キョク`→`DIST` que forma `TV DIST`). En `rec 89/92/93`, `NEW` se concatena con `1`/`2` + kana `ごう` de la grilla (`NEW 1 ごう`). | Traducir `y=92..103, x=0..120` conforme a los quads de `spotname01.spr3d` (`rec 106`, etc.); corregir `LAWYER`, `JONAN`, `BIG ARENA`, `STN`; documentar o resolver la composición `NEW 1 ごう` en `spotname01.spr3d`. |
| **Medio** | `tools/nds_translate/menu_edit.py:134, 595` (`button3D.tex`) | En `button3D.spr3d`: `rec 0` usa `(u=192, v=144, w=40, h=16)` para `された!`, pero `edit_button3d` dibuja `BINDER!` en `(190, 144, 50, 17)` (sobresale 2px a la izquierda y 8px a la derecha, recortando el final y borrando los 2 cuadros de UI en `x=232..239`). En `rec 2`, `Hard` ocupa `u=0..68` y `Normal` `u=68..112`, pero `BUTTON3D_LINES` inicia `Normal` en `x=66` (2px dentro del quad de `Hard`). | Encajar `BINDER!` en `(192, 144, 40, 16)` sin tocar `x=232..239`, y mover `Normal` a `x=70, max_width=40` (estrictamente dentro de `68..112`). |
| **Medio** | `tools/nds_translate/menu_edit.py:2016-2024` (`card_tradewin.tex`) | `edit_card_tradewin` solo borra `w=80` (`32..112`) y `w=64` (`32..96`), dejando **japonés residual `ード` y `ド`** visibles en `x=112..127, y=192` y `x=96..111, y=208` (`out/validation/ycard.paz__card_tradewin.tex_compare.png`). Aunque `card_tradewin.spr3d` recorta `w=80`/`w=64`, incumple atlas limpio y omite la sombra original `(index=1, alpha=6)`. | Limpiar hasta `x=128` (`w=96`) las filas `y=192/208/224` manteniendo el texto centrado dentro de `80px`/`64px`, y opcionalmente añadir sombra `(1, 6)`. |
| **Medio** | `tools/nds_translate/menu_edit.py:189-239, 706-708` (`mes_scan.tex`) | Siguen presentes los residuos japoneses **`ダブル`** (`x=232..255, y=16..31`) y **`]`** (`x=248..255, y=32..52`) señalados en `docs/ui-audit-report.md` §2.2 (`out/validation/ycard.paz__mes_scan.tex_compare.png`). No están referenciados por `mes_scan.spr3d`, pero quedaron sin limpiar. | Agregar `fill_rect` para `(232, 16, 24, 16)` y `(240, 32, 16, 24)` en `edit_mes_scan`. |
| **Medio** | `tools/nds_translate/tutorial_edit.py:71-106` (`tut_D02..04.scr`) | `tut_D00.scr` fue compactado a 9 líneas (filas `4..21`), pero **`tut_D02.scr`, `tut_D03.scr` y `tut_D04.scr` siguen teniendo 10 líneas** (filas `4..23`, tocando el borde inferior `y=192`, frente a originales JP en filas `4..19` y `4..13`). | Compactar `tut_D02..04.scr` a `<=9` líneas (eliminando una línea en blanco) igual que `tut_D00.scr`. |
| **Medio** | `tests/test_translate_texture_patches.py:43-130` | Solo prueba una ROM **sintética** de 2 archivos (`file_id` 5 y 7) con 2 parches de 4 bytes. No valida integridad/esquema de `data/ganbaride/texture-patches.json`, ni cubre casos de `translate.py` como `.paz` de solo-textura reubicado (`appended`), entrada FAT vacía `(0, 0)`, offset fuera de rango o error LZS en `--strict`. | Añadir tests unitarios para `appended` en solo-textura, FAT `(0,0)`, offset fuera de rango y LZS corrupto en `--strict`, además de una validación del esquema de `data/ganbaride/texture-patches.json`. |
| **Bajo** | `tools/nds_translate/menu_edit.py:245, 287, 301` (`mmenu_under0.tex`) | En `mmenu_under0.spr3d`, `rec 3` y `rec 72` concatenan `(0,480)` `TAKE OVER` + `(0,272)` `TRANSFER?`, formando `"TAKE OVER TRANSFER?"` redundante. Además, `(128, 416, 128, 16)` borró el `!` compartido en `(248, 416, 8, 16)` referenciado por `rec 12`/`79`. | Ajustar `(0, 480)` + `(0, 272)` para que compongan una frase natural (p. ej. `CARRY OVER` + `CARDS?` o `TRANSFER` + `DATA?`) y evaluar preservar `(248, 416, 8, 16)`. |
| **Bajo** | `tools/nds_translate/menu_edit.py:1044-1056` (`freeride_cardgetBG.tex`) | El rectángulo redondeado horizontal `(42, -24, 214, 59)` deja visible debajo de su esquina inferior derecha un borde del óvalo azul inclinado original (`x=170..215, y=55..73`). | Cubrir/suavizar la zona inferior derecha del óvalo original o ajustar la geometría del cartel. |
| **Bajo** | `tools/nds_translate/menu_edit.py:1387` (`strategy.char`) | Persiste el `!` con borde rojo en `(64, 152)` debajo de `NOW!`, pudiendo producir `NOW!!` si `strategy.spr2d` lo concatena. | Verificar `strategy.spr2d`; si lo concatena, quitar `!` de `"NOW!"` o limpiar `(64, 152)`. |
| **Bajo** | `tools/nds_translate/tex.py:299-312, 404, 472-482` | 1) `to_image()`/`save_png()` ignoran `alpha_at()` en texturas A3I5/A5I3 (`flags=1/6`), renderizando píxeles con `alpha=0` como opacos. 2) `parse_4bpp()` tiene docstring obsoleto y, si `width=None`, usa `tiles_w` en lugar de `8 << fmt`. 3) `set_index`/`indices_from_image` usan `x & 1` en vez de `position & 1` (inofensivo para anchos pares). | Soportar RGBA o componer alfa en `to_image()` para formatos con canal alfa; actualizar docstring y default de `width` en `parse_4bpp()`. |
| **Bajo** | `translate.py:319-320, 423-428` | `capacity = u32(raw, 0x14)` y `struct.pack_into("<I", raw, 0x14, capacity)` tratan como `u32` el campo `device_capacity` de 1 byte (`0x14`, reservado `0x15..0x17` casualmente en `[0,0,0]` en esta ROM). Tampoco se valida `file_id < fat_size // 8`. | Leer/escribir `raw[0x14]` como `u8` y validar límites de `file_id` contra `u32(raw, 0x4C) // 8`. |
| **Bajo** | `docs/texture-report.md:58`, `docs/tex-format.md:86-165`, `docs/ui-audit-report.md:33` | 1) `texture-report.md:58` dice `175` `.paz` de solo-textura; el valor real actual es **`176`** (`182` en `texture-patches.json` menos `6` compartidos con `patches.json`). 2) `tex-format.md:165` tiene typo `ytll2.paz` (`yttl2.paz`). 3) `tex-format.md` y `texture-report.md` afirman erróneamente que `menu_card` preserva iconos, `menu_card2` tradujo toda la columna derecha sin recortar `View`, y que `select2D`/`photoview`/`story_map0`/`sc040_09_00` están limpios. 4) `ui-audit-report.md` sigue llamando A5I3 a `flags=1` (`card_tradewin.tex`), cuando `tex.py` y `tex-format.md` lo identifican correctamente como **A3I5**. | Corregir las cifras (`176`), el typo `yttl2.paz`, la denominación A3I5 en `ui-audit-report.md` y actualizar el estado real de las pantallas tras corregir los bugs críticos. |

---

## Checks verificados correctamente

- **ROM final y copias:** `out/ganbaride-full/ganbaride.en.nds` y `C:\Users\tendo\OneDrive\barkley\Gambaride-DS-EN.nds` existen, miden `134,217,728` bytes, tienen SHA-1 `eefce962f28651bc6afe90d5513b27ae07c31592` y cabecera válida (`0x14=10`, `0x80=134217728`, CRC-16/ARC `0xed72` verificado).
- **Aplicación 100% de parches de textura:** verificado byte a byte directamente sobre la ROM final: **264/264** entradas (`899,464` bytes) de `data/ganbaride/texture-patches.json` están presentes en la ROM reconstruida (0 fallos).
- **Unión de `file_id` y `--strict` en `translate.py:309-455`:** procesa la unión ordenada de `31` `.paz` de texto y `182` `.paz` de textura (`207` totales, `176` de solo-textura), contabiliza `texture_missing` en FAT vacío, fallo de decodificación, miembro faltante u offset fuera de rango, y falla con código `1` bajo `--strict`.
- **Suite de tests:** `python -m pytest tests/` ejecutado con **69 passed** (0 fallos).
- **Geometría NDS real y formatos en `tools/nds_translate/tex.py`:** escaneo sobre las **5,459** texturas `tex\0` de la ROM original (`flags`: `1`=176, `2`=6, `3`=3,214, `4`=1,286, `5`=212, `6`=565) → **0 errores de parseo** (excluyendo `flags=5` TEX4x4 que lanza `ValueError` como corresponde). Empaquetado A3I5 (`flags=1`: índice 5-bit `0x1F`, alfa 3-bit `>>5`) y A5I3 (`flags=6`: índice 3-bit `0x07`, alfa 5-bit `>>3`) confirmados contra hardware NDS y paletas/texels reales de la ROM (`card_tradewin.tex` tiene 16 colores y alfas `{0, 6, 7}`; `flags=6` tiene 8 colores). Excepciones `fmt=6` limitadas exclusivamente a los únicos 3 archivos existentes en la ROM (`adv_cmn0/1/adv_font.tex`, `ycard/card_font.tex`).
- **Correcciones P0 verificadas visualmente y por bytes:**
  - `stt_*_bst.tex`: **128×32 4bpp** correcto; `ACC00_bst`/`ACC01_bst` (únicos 2 de 80 con `palette[0]=(255,255,255)`; ningún `*_NL.tex` tiene `palette[0]` distinto de negro) ya no mapean tinta al índice 0 transparente.
  - `yttl1.paz/ttl_logo0.tex`: **256×128 8bpp** limpio, sin solapamiento, preservando índice 0 (`(0,0,0)`) como fondo transparente.
  - `fk_gm_m2d1/2.paz/freeride_cardgetBG.tex`: **256×256 8bpp** con texto `CARD OUTLET` correcto.
- **Correcciones P1 confirmadas limpias:**
  - `DEN04` (`LINER FORM`) y `ZER01` (`ZERO FORM`) en `*_NL.tex` y `*_bst.tex`.
  - `title_under1.char` (`TOUCH TO START!`), `story_scr4..9.scr` (anclaje inferior, `OR PRESS A / TO CONFIRM!`), `story_scr0.char` (`.` y `,` alineados a línea base), `story_scr11.scr` (`SCAN HEAD AND / TORSO LARGE / AND CLEARLY!` con énfasis), `story_photo0.tex` (`SEND`), `CF_scanUP01.tex` (`UP` verificado por píxeles), `select3D.tex` (sin `!` huérfano), `ver1..9_title.char` (marco centrado `20..236`), `CF_scan01.char` (`SLIDE TO / SCAN CARD!`), `tut_D00.scr` (compactado a 9 líneas).
  - Composiciones `.spr3d` verificadas pixel a pixel: `spotname01` `rec 28` (`GROUND`), `rec 0` (`LIGHT`), `rec 33` (`AMUSEMENT PARK`) y `new_ver` `rec 3` (`SET` unido desde las dos mitades `28x12`) se recomponen limpiamente en pantalla.
  - Limpieza de duplicados: `BUTTON3D_LINES` y `_nitro_ink_width` existen una sola vez en `tools/nds_translate/menu_edit.py`.
  - Previews en `out/validation/`: `253` tríos (`*_before.png`, `*_after.png`, `*_compare.png`, `759` PNGs en total).

---

## Postura sobre exclusiones conocidas

- **`title_under1.char` (microtexto legal ~5px):** **Aceptable dejarlo intacto.** Son 3 líneas de copyright (`© 石森プロ...`, `© BANDAI...`) prácticamente ilegibles a resolución NDS; no constituyen texto de UI funcional y preservar avisos legales es buena práctica.
- **`freeride_cardgetBG.tex` (texto impreso en la foto del compartimento):** **Aceptable como arte fotográfico diegético** (es la etiqueta física fotografiada en perspectiva dentro de la ranura del mueble arcade y no afecta la navegación ni la comprensión del juego). Conviene corregir la documentación: las 3 líneas superiores (`おねがい！ カードは1枚ごとに取り出してください。`) miden ~6–8px y sí son legibles en el PNG 256×256, no solo ~4px.

---

## Riesgos o regresiones no cubiertas por los tests

1. **Cero tests de integración geométrica contra `.spr3d` / `.spr2d` / `.nsbmd`:** ninguno de los 69 tests verifica que los rectángulos dibujados por `menu_edit.py` queden dentro de los quads UV/OAM reales de la ROM ni que no pisen sprites vecinos. Esa brecha permitió que pasaran inadvertidos los 7 bugs críticos de Fase B (`select2D`, `menu_card`, `menu_card2`, `story_map0`, `photoview`, `sc040_09_00`, `story_spr0`).
2. **Previews 2D sin composición de sprites ni canal alfa:** `out/validation/` muestra los atlas planos con banco de paleta 0 (`CF_scanUP01.tex` aparece casi negro y `card_tradewin.tex` ignora el canal alfa) y no renderiza los records compuestos de `.spr3d`/`.spr2d`, ocultando recortes como `IEW CL` o `TEAM ST`.
3. **Falencias en cobertura de `translate.py`:** si un `.paz` con solo texto falla al descomprimirse o le falta un miembro (`translate.py:334-345`), `--strict` no lo detecta (`missing` no se incrementa). Además, los tests de `translate.py` no ejercitan la reubicación (`appended`) de un `.paz` de solo-textura ni validan el artefacto real `data/ganbaride/texture-patches.json`.
4. **Falta pasada manual en emulador:** indispensable tras corregir los 7 hallazgos críticos, en especial para confirmar `sc040_09_02.tex` (`RIDE POWER +`), los botones `VIEW`/`CLOSE` de `menu_card2.tex`, `new_ver.tex` en animación de desbloqueo, `card_tradewin.tex` con blending A3I5 en hardware NDS y las pantallas `tut_D02..04.scr`.

---

## Prompt de respuesta (remediación para el agente implementador)

```text
Leé `docs/ui-audit-verification.md` completo y remediá TODOS los hallazgos críticos, medios y bajos antes de volver a cerrar Fase B (P1). No modifiques nada fuera del alcance de Fases A/B (Fase C / P2 queda fuera).

Contexto y archivos clave:
- ROM original: `C:\repos\nds\5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds`
- ROM salida: `out/ganbaride-full/ganbaride.en.nds` (y actualizar copia en `C:\Users\tendo\OneDrive\barkley\Gambaride-DS-EN.nds` solo al finalizar y verificar)
- Archivos a intervenir: `tools/nds_translate/menu_edit.py`, `tools/nds_translate/tutorial_edit.py`, `tools/nds_translate/tex.py`, `translate.py`, `tests/test_translate_texture_patches.py` (y nuevos tests de verificación geométrica), `docs/tex-format.md`, `docs/texture-report.md`, `docs/ui-audit-report.md`.

### 1. Correcciones CRÍTICAS obligatorias (verificar cada una contra sus `.spr2d`/`.spr3d`/`.nsbmd` reales)
1. `fk_gm_m2d.paz/select2D.char` (`menu_edit.py:1873-1920`):
   - Inspeccioná todos los records de `select2D.spr2d` (14 bytes/OAM).
   - Preservá intactos los 9 dígitos `1..9` en `atlas=(112..247, 192)` (`rec 31..38`).
   - No sobrescribas `y=193..216` con oraciones corridas: traducí cada bloque exactamente dentro de las celdas OAM de `rec 0`, `rec 30` y `rec 39` (o parcheá `select2D.spr2d` si hace falta recomponer los fragmentos).
   - Alineá `BACK` dentro del OAM `atlas=(224, 0, 32x16)` y `rec 0` (`(64..128, 208)`).
   - Corregí `9だんです` → `IS SET 9` y `ゲームバトル` → `GAME BATTLE` encajado dentro del rect `rec 30 (88, 112, 32x8)` sin recortes.
2. `ycard.paz/menu_card.tex` (`menu_edit.py:32, 59, 1150-1153`):
   - Reducí el rect de `ALL CARDS` para respetar `menu_card.spr3d` `rec 0`: `(0, 96, 20, 16)` (`ALL`) + `(32, 96, 40, 16)` (`CARDS`).
   - Restaurá intactos los 3 iconos de atributo `力`/`技`/`速` en `x=72..99, y=96..111` (`rec 44/46/48`).
   - Traducí `(100, 100, 36, 12)` (`スペシャル`, `rec 50`) como `SPEC`.
   - Ampliá `MENU_CARD_CLEAR_RECTS[0]` desde `x=157` (`w=69`) para borrar el trazo vertical de 1px en `x=163, y=172`.
3. `ycard.paz/menu_card2.tex` (`menu_edit.py:142-169, 650-658`):
   - Traducí o limpiá el residual japonés `ミル` en rojo en `(204, 60, 20, 12)`.
   - Inspeccioná `menu_card2.spr3d` (`rec 93..96`) y `ycard.bin` para ubicar `VIEW` y `CLOSE` en `y=240` sin que `rec 95/96` (`u=160, v=240, w=32, h=16`) recorte `"IEW CL"`.
4. `ads_00..05.paz/story_map0.tex` + `.spr3d` (`menu_edit.py:352-400, 919-939`):
   - Agregá la etiqueta faltante en `(204, 92, 30, 12)` (`PLANT` o `STN` para `POWER PLANT`/`POWER STN`, o limpiá el patrón punteado y escribí el sufijo que espera `edit_story_map0_spr3d` en `rec 5`/`105`).
   - Traducí `(64, 116, 20, 12)` `キタ` → `NORTH`.
   - Corregí las traducciones erróneas: `(16,104)` `パーク` → `PARK` (no `SOGO`), `(16,140)` `センセイ` → `SENSEI` (no `CENTER`), `(92,140)` `ベンゴシ` → `LAWYER` (no `PENGUIN`), `(76,152)` `ジョーナンジョシ` → `JONAN` (no `SHOPPING`), `(168,140)` `ビッグアリーナ` → `BIG ARENA` (no `BIG AREA`), `(144,192)` `ジュウタクガイ` → `RESIDENTIAL` (no `MIDOURIN`), `(52,204)` `コウガイ` → `SUBURBS` (no `RESIDENTIAL`).
5. `pictwatch.paz/photoview.tex` (`menu_edit.py:1939-1962`):
   - Ajustá estrictamente a `photoview.spr3d` `rec 0`: `VIEW` en `(32, 32, 24, 16)`, `BACK` en `(56, 32, 32, 16)`, `SLIDESHOW` en `(88, 32, 64, 16)`.
   - Preservá intacto el icono circular púrpura en `(152, 32, 16, 16)`.
6. `btl_MAIN.paz/sc040_09_00.tex` y `sc040_09_02.tex` (`menu_edit.py:1989-2008`):
   - En `sc040_09_00.nsbmd`, `shp[23]` mapea `U=[0..48], V=[56..64]` (`48x8px`): ajustá el texto dentro de `48x8` (p. ej. `TEAM HP`) o parcheá los UV/vértices de `shp[23]` en `sc040_09_00.nsbmd` para que no se recorte a `TEAM ST`.
   - Verificá el ancho UV real de `sc040_09_02.tex` (`ライドパワー +`, ~48px originales) y ajustá el texto/margen vertical (`y=15..23`) para evitar recorte o colisión con barras y dígitos.
7. `story_spr0.char` (`menu_edit.py:1351-1352`):
   - Respetá los 2 sprites separados de `story_spr0.spr2d` `rec 0` (`(192..215, 0)` y `(216..239, 0)`): dibujá `SET` íntegramente dentro de `(192, 0, 24, 16)` (sin tocar `STAMINA` en `143..190`) y limpiá `(216, 0, 24, 16)` a `0`.

### 2. Correcciones MEDIAS y BAJAS
- `spotname01.tex`: traducí `y=92..103, x=0..120` (referenciado por `rec 106` y otros quads de `spotname01.spr3d`), corregí `LAWYER`, `JONAN`, `BIG ARENA` y `STN` (`TV STN`), y documentá/resolvé `NEW 1 ごう` en `rec 89/92/93`.
- `button3D.tex`: ajustá `BINDER!` dentro de `(192, 144, 40, 16)` preservando `x=232..239`, y mové `Normal` a `x=70, max_width=40` para no invadir `Hard` (`0..68`).
- `card_tradewin.tex`: limpiá hasta `x=128` (`w=96`) en `y=192/208/224` para eliminar los restos `ード`/`ド` fuera de los quads `80px`/`64px` (manteniendo el texto dentro de `80px`/`64px`) y evaluá agregar sombra `(1, 6)`.
- `mes_scan.tex`: limpiá los restos `ダブル` (`232, 16, 24, 16`) y `]` (`240, 32, 16, 24`).
- `tutorial_edit.py`: compactá `tut_D02.scr`, `tut_D03.scr` y `tut_D04.scr` a `<=9` líneas igual que `tut_D00.scr`.
- `mmenu_under0.tex`: corregí la redundancia `"TAKE OVER TRANSFER?"` en `rec 3`/`72` y verificá si conviene preservar `!` en `(248, 416, 8, 16)`.
- `freeride_cardgetBG.tex`: limpiá el borde residual del óvalo azul inclinado en `x=170..215, y=55..73`.
- `strategy.char`: verificá `strategy.spr2d` respecto al `!` rojo en `(64, 152)` debajo de `NOW!`.
- `tex.py`: soportá canal alfa (RGBA) en `to_image()` para A3I5/A5I3 (`flags=1/6`), actualizá el docstring y default de `width` en `parse_4bpp()`, y usá `position & 1` en 4bpp.
- `translate.py`: leé/escribí `device_capacity` (`0x14`) como `u8` (no `u32`), validá `file_id < fat_size // 8`, y asegurate de que errores en archivos de texto también fallen bajo `--strict`.
- Tests: ampliá `tests/test_translate_texture_patches.py` (reubicación `appended` de solo-textura, FAT `(0,0)`, offset fuera de rango, LZS corrupto en `--strict`, validación de esquema de `data/ganbaride/texture-patches.json`) y agregá validación automatizada de límites UV/OAM contra `.spr3d`/`.spr2d` para evitar regresiones futuras.
- Docs (`docs/tex-format.md`, `docs/texture-report.md`, `docs/ui-audit-report.md`): corregí `176` `.paz` de solo-textura (no `175`), typo `ytll2.paz` → `yttl2.paz`, A3I5 en `ui-audit-report.md`, nota `~6–8px` para la foto de `freeride_cardgetBG.tex`, y cifras/SHA-1 finales.

### 3. Reconstrucción y evidencia obligatoria antes de reportar cierre
1. Regenerá `data/ganbaride/texture-patches.json` con `ganbaride-menu-build`.
2. Reconstruí `out/ganbaride-full/ganbaride.en.nds` con `python translate.py ... --strict` verificando 100% de parches aplicados, 0 missing, 0 overflows, 0 non-ASCII.
3. Generá previews antes/después en `out/validation/` (con RGBA/alfa para A3I5 y renders compuestos de los records críticos de `select2D`, `menu_card`, `menu_card2`, `story_map0`, `photoview`, `story_spr0`, `button3D`, `spotname01`, `new_ver`) e inspeccionalos visualmente.
4. Ejecutá `python -m pytest tests/` (100% en verde) y actualizá la copia en OneDrive solo tras verificar todo.
5. Devolvé el resumen con nuevo SHA-1, conteo de parches/bytes, tests ejecutados y confirmación punto por punto de cada uno de los 7 hallazgos críticos.
```
