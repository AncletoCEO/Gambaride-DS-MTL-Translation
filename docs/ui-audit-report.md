# Auditoría de cobertura de traducción UI y texturas — Ganbaride (NDS)

> Fecha: 2026-12-15  
> Base auditada: `data/ganbaride/texture-patches.json` (257 patches / 910,673 bytes), `tools/nds_translate/menu_edit.py`, `tools/nds_translate/tex.py`, `translate.py`, `out/ganbaride-full/ganbaride.en.nds` (SHA-1 `0044d809a1f2282fff1c55d4b4d964d97fee4977`) comparado contra las texturas JP originales intactas en `out/ganbaride-full/ganbaride-smoke.en.nds`.

---

## 1. Bloqueantes críticos del pipeline (P0)

### 1.1. `translate.py` descarta silenciosamente 222 de 257 parches de texturas (86%)

- **Archivo:** `translate.py` (líneas 306–363).
- **Causa:** El bucle principal itera únicamente sobre `patches["files"]` (los 31 `.paz` que contienen strings de texto en `data/ganbaride/patches.json`) y solo aplica `texture_patches.get(file_id, [])` dentro de ese bucle.
- **Impacto verificado en `ganbaride.en.nds`:**
  - Aplicados: **35 parches** (354,006 bytes) en solo **6 `.paz`**: `adv_cmn0.paz`, `adv_cmn1.paz`, `fk_gm_m2d1.paz`, `fk_gm_m2d2.paz`, `ycard.paz`, `yttl0.paz`.
  - **Descartados silenciosamente:** **222 parches** (556,667 bytes) en **176 `.paz`** que no tienen texto en `patches.json`:
    - `yttl1.paz` (logo del título, subtítulo, menú principal `mmenu_under0.tex`, pantallas de ayuda `story_scr4..9.scr`, `story_scr0.char`, `story_spr0.char`).
    - `btl_MAIN.paz` (`strategy.char`, `vs_font.char`, `menu_lump.char`, `vs2p_info0.char`).
    - `backup.paz` (`backup.tex`), `fk_photo.paz` (`story_photo0.tex`), `fk_cmpscan.paz` (`CF_scanUP01.tex`), `fk_gm_m2d.paz` (`select3D.tex`), `pictwatch.paz` (`photo_UP.char`), `st_test.paz`.
    - `ads_00..05.paz` (`story_map0.tex` + `story_map0.spr3d`).
    - `fk_tuto00..60.paz` (los 26 tutoriales `tut_D*.scr`).
    - Todos los rótulos de Riders: `btl_R1G00`/`btl_R2G00`, los 80 `ent_*_NL.tex` y los 80 `stt_*_bst.tex`.
- **Solución requerida:**
  - En `translate.py`, construir la lista unificada de archivos a procesar combinando `patches["files"]` y todos los `file_id` presentes en `texture_patches` (ordenados por `file_id`).
  - Reportar en consola los parches de textura aplicados (`Texture patches applied: X/Y`) y añadir un test automatizado que verifique que los 257+ parches se aplican sobre los `.paz` de solo-textura.

### 1.2. `tools/nds_translate/tex.py` malinterpreta la cabecera NDS `tex\0`

En las texturas 3D NDS (`fmt != 256`, es decir, todo lo que no es `.char`), los campos de la cabecera de 40 bytes corresponden directamente a los parámetros de GPU NDS (`TEXIMAGE_PARAM`):

| Offset | Tipo | Significado real | Error anterior en `tex.py` |
|---|---|---|---|
| `0x06` | `u16` (`flags`) | Formato NDS: `1`=A3I5, `2`=2bpp (4 col), `3`=4bpp (16 col), `4`=8bpp (256 col), `5`=TEX4x4 comprimida, `6`=A5I3 | Solo contemplaba 4bpp/8bpp |
| `0x08` | `u16` (`fmt`) | `S = log2(width) - 3` → **`width = 8 << fmt`** (salvo `fmt=256` que es `.char`, o `fmt=6` especial en `adv_font.tex`/`card_font.tex`) | Lo interpretaba como "palette first/last" |
| `0x0A` | `u16` (`fmt2`) | `T = log2(height) - 3` → **`height = 8 << fmt2`** | Ignorado para no-`.char` |
| `0x10` | `u32` (`tw`) | **Tamaño de paleta en bytes** (`32` en 4bpp, `512` en 8bpp, variable en TEX4x4) | Lo interpretaba como ancho (`512` → creía que eran 512px de ancho) |
| `0x14` | `u32` (`th`) | Cantidad de bancos de paleta (`1` o `16`/`32`) | Lo interpretaba como alto en tiles |
| `0x18` | `u32` (`pal_end`) | Offset final del bloque de paleta (`40 + pal_size`) | Correcto |
| `0x1C` | `u32` (`pix_sz`) | Tamaño del bloque de píxeles/texels (en TEX4x4 le sigue `pix_sz // 2` bytes de tabla de índices de paleta) | Correcto |

**Regresiones directas ya presentes en los parches por este bug:**

1. **`stt_*_bst.tex` (los 80 archivos) — CORRUPCIÓN TOTAL EN NDS:**
   - Cabecera real: `flags=3, fmt=4, fmt2=2` → **128×32 4bpp** (2,048 bytes).
   - `menu_edit.py` (`edit_rider_bst`) los decodificó/escribió con `parse_4bpp(data, width=256)` (**256×16**). Al leerse en NDS como 128×32, las mitades izquierda y derecha se entrelazan fila por medio, dejando todos los nombres ilegibles.
   - Además, en `stt_ACC00.paz/ACC00_bst.tex` y `stt_ACC01.paz/ACC01_bst.tex`, `palette[0]` es `(255, 255, 255)` (índice 0 = transparente en NDS). El cuantizador `nearest()` nunca debe mapear tinta visible blanca al índice 0 (debe buscar solo en `range(1, len(palette))`).
2. **`yttl1.paz/ttl_logo0.tex` — GEOMETRÍA ERRÓNEA + SOLAPAMIENTO:**
   - Cabecera real: `flags=4, fmt=5, fmt2=4` → **256×128 8bpp** (32,768 bytes), **no** 512×64 con "dos mitades".
   - Al dibujar dos copias en 512×64, en NDS el logo queda duplicado/estirado 2× en vertical y `KAMEN RIDER BATTLE` se superpone con la parte superior de `GANBARIDE`. Debe redibujarse directamente sobre un único lienzo de **256×128**.
3. **`fk_gm_m2d1.paz` y `fk_gm_m2d2.paz` / `freeride_cardgetBG.tex` — GEOMETRÍA ERRÓNEA + MALA TRADUCCIÓN:**
   - Cabecera real: `flags=4, fmt=5, fmt2=5` → **256×256 8bpp** (65,536 bytes), **no** 512×128.
   - El letrero original dice `カードでぐち` (**CARD OUTLET** / **CARD SLOT** / **CARD DISPENSER**, la boca física de salida de cartas), no `CARD LOTTERY` (se confundió con `カードでくじ`). Debe redibujarse una sola vez en **256×256**.

> Nota sobre excepciones de `tex.py`: `adv_cmn0/1.paz/adv_font.tex` (`fmt=6`, palette-last) y `ycard.paz/card_font.tex` (`fmt=6`, 4-color linear) tienen un layout específico ya cubierto por tests en `tests/test_tex.py`. Cualquier cambio en `tex.py` debe mantener `pytest tests/` 100% en verde y respetar el layout de `adv_font.tex` y `card_font.tex`.

---

## 2. Regresiones y errores en traducciones YA aplicadas (P1 / P2)

### 2.1. P1 — Nombres de Rider incorrectos y errores graves de traducción

| Archivo / Miembro | Ubicación / Código | Original JP verificado | Traducción actual (ERRÓNEA) | Corrección requerida |
|---|---|---|---|---|
| `ent_DEN04.paz/DEN04_NL.tex` + `stt_DEN04.paz/DEN04_bst.tex` | `RIDER_NAME_LABELS["DEN04"]` | `仮面ライダー電王 ライナーフォーム` | `KAMEN RIDER DEN-O / WING FORM` | **`KAMEN RIDER DEN-O` / `LINER FORM`** |
| `ent_ZER01.paz/ZER01_NL.tex` + `stt_ZER01.paz/ZER01_bst.tex` | `RIDER_NAME_LABELS["ZER01"]` | `仮面ライダーゼロノス ゼロフォーム` | `KAMEN RIDER ZERONOS / VEGA FORM` | **`KAMEN RIDER ZERONOS` / `ZERO FORM`** |
| `yttl1.paz/title_under1.char` | `edit_title_under1_char` `(17,8,120,16)` | `タッチしよう！` | `CARD BATTLE WAR!` | **`TOUCH TO START!`** (o `TOUCH SCREEN!`) |
| `yttl1.paz/story_scr4.scr` | `STORY_HELP_LINES["story_scr4.scr"]` | `タッチや✚でせんたく。もういちどタッチするかⒶボタンでけっていだ！` | `OR PRESS B TO CONFIRM!` | **`OR PRESS A` / `TO CONFIRM!`** |
| `yttl1.paz/story_scr4..9.scr` + `story_scr0.char` | `edit_story_scr` / `edit_story_scr0_char` | Texto en mitad inferior (filas ~14–22) y punto en línea base | Centrado en toda la pantalla (puede pisar UI superior) y `.` flota en el centro vertical como `・` | Conservar anclaje en mitad inferior y alinear `.` y `,` a la línea base de la celda 16×16 |
| `adv_cmn0/1.paz/story_scr11.scr` | `STORY_SCR11_LINES` | `あたまとどうたいをおおきくはっきりスキャンしよう！` (rojo = énfasis visual) | `COLOR HEAD AND TORSO RED, THEN SCAN CLEARLY!` | **`SCAN HEAD AND` / `TORSO LARGE` / `AND CLEARLY!`** |
| `story_spr0.char` (`yttl1`, `adv_cmn0/1`) | `STORY_SPR0_LABELS` `(143,0)` | `タイリョク` | `TYPE` | **`STAMINA`** |
| `story_spr0.char` | `STORY_SPR0_LABELS` `(191,0)` | `ダイ ダン` (`第〜弾`) | `NAME` | **`SET`** (o `VOL.`) |
| `story_spr0.char` | `STORY_SPR0_LABELS` `(191,17)` | `ゼンブ` | `STAMINA` | **`ALL`** (o `TOTAL`) |
| `story_spr0.char` | `STORY_SPR0_LABELS` `(191,33)` | `シュウ` (semana del calendario) | `COST` | **`WEEK`** |
| `story_spr0.char` | `STORY_SPR0_LABELS` `(185,112)` y `(185,128)` | `コンプリート` (inactivo / activo) | `NEXT LEVEL` (×2) | **`COMPLETE`** (×2) |
| `btl_MAIN.paz/strategy.char` | `STRATEGY_LABELS` `(62,129)` | `しろ!` (de `ボタンを れんだ しろ!`) | `YELLOW` | **`FAST!`** o **`NOW!`** (`PRESS` / `MASH` / `NOW!` o `BUTTON` / `MASH` / `NOW!`) |
| `btl_MAIN.paz/strategy.char` | `STRATEGY_LABELS` `(178,224)` | `Wライダーひっさつ!` | `RIDER FINISHER!` | **`W RIDER FINISH!`** (o `DOUBLE FINISH!`) |
| `fk_photo.paz/story_photo0.tex` | `edit_story_photo0` `(145,34)` | `Ⓐ テンソウ` (転送 = transferir/enviar) | `POWER` | **`SEND`** (o `TRANSFER`) |
| `fk_cmpscan.paz/CF_scanUP01.tex` | `CF_SCANUP01_LINES` `(50,35)` | `アップ` | `Minus` | **`UP`** (o `Plus`) |
| `fk_gm_m2d1/2.paz/freeride_cardgetBG.tex` | `edit_freeride_cardget_bg` | `カードでぐち` | `CARD LOTTERY` | **`CARD OUTLET`** (o `CARD SLOT`), a 256×256 |
| `adv_cmn0/1.paz/spotname01.tex` | `SPOTNAME01_RECTS` + tiras | `デリシオッソ`, `ジンジャ`, `サイキョウ`, `グラウンド`, y sin traducir `センセイ` (y116), `ライト` (y176), `このみ` (y192), `しん/りゅうき` (y216–240) | `DELUSION`, `JUNGLE`, `MIGHTY`, **`GROND T`** (recorte roto), japonés residual | `DELICIOSSO`, `SHRINE`, `SAIKYO`, arreglar blit de `GROUND`, traducir `センセイ` (`SENSEI`), etc. |
| `ads_00..05.paz/story_map0.tex` | `STORY_MAP0_RECTS` y `STORY_MAP0_DARK_RECTS` | `データをセーブしました` / `すすめる` / `しゅうりょう`; `デリシオッソ`, `ジンジャ`, `ジュウタクガイ`, `ワンガン`, `オモチャヤ`, `アミューズメント`, `グラウンド`, `コウドウ`, `タイカイジムキョク` | `DASH MODE SET` / `ENJOY` / `COMPLETE`; `DELUSION`, `JUNGLE`, `MIDOURIN`, `4TH FL`, `OMOTE`, `ITEM STORE`, `JUNK`, `KONDO MAIKAI OFFICE` | **`DATA SAVED!`** / `NEXT` / `END`; `DELICIOSSO`, `SHRINE`, `RESIDENTIAL`, `BAYSIDE`, `TOY SHOP`, `AMUSEMENT`, `GROUND`, `HALL`, `TOURNEY HQ` |

### 2.2. P2 — Japonés residual, solapamientos, recortes y código duplicado

- **`ycard.paz/menu_card2.tex`**: Siguen en japonés **>15 etiquetas** que `docs/texture-report.md` daba por traducidas: columna derecha (`ヒッサツワザ`, `ライダースキル`, `コウゲキ`, `ボウギョ`, `タイリョク`, `コウエイ`, `レアリティ`, `ゾクセイ`, `こうか`, `みる`, `とじる`), bloque medio (`カード`, `スペシャル`, `カードせつめい`, `はい`/`いいえ` ×2) y `びょう` en y208. Además `View` queda levemente recortado en borde superior/izquierdo.
- **`ycard.paz/menu_card.tex`**: Quedan sin traducir `ナラビカエ` (SORT) y `バインダー` (BINDER) en y216; `モドル` (y228) se tradujo como `MDL` en vez de `BACK`; `(100,100,36,12)` `SPEC` está en la fila de `ALL CARDS` pisando los iconos de atributo; `SWAP` y `DEL` se tocan (`SWAPDEL`).
- **`ycard.paz/mes_scan.tex`**: Bug directo en `MES_SCAN_RECTS` (`menu_edit.py` líneas 188–189): `(112,32,128,16)` `"KAMEN RIDER W'S"` es sobrescrito inmediatamente por `(112,32,112,16)` `"KAMEN RIDER W"`, dejando `KAMEN RIDER W   S` + residuos japoneses `ダブル` y `]`. Colisiones horizontales: `NOW!MODE`, `THIS CARD ISMISMATCH!MEMORYCHANGE`, `W CYCLONE JOKERFIGHT!`.
- **`fk_gm_m2d1/2.paz/button3D.tex`**: Queda sin traducir **`カードはバインダーについかされた!`** ("Card added to Binder!") en y150–176; `Normal` y `Easy` se pegan (`NormalEasy`); queda un `/` rojo sobrante tras `Choose difficulty`.
- **`fk_gm_m2d.paz/select3D.tex`**: Queda un `!` japonés huérfano a la derecha (`Not enough GP!    !`) porque el rectángulo de borrado (`width=130`) se queda corto.
- **`yttl1.paz/mmenu_under0.tex`**: `(0,272)` `つぎますか` (continuación de `カードをひきつぎますか` = "Transfer cards?") se tradujo como `THE CARD` (debería ser `CARRY OVER?` / `TRANSFER?`); queda `!` sobrante tras `GP INCREASED!`; múltiples rótulos se tocan (`ERASEMAIN MENU`, `WAITFIND`, `PASSWORD1P`, `TAKE OVERWHERE TO SAVE`, `DATA EXISTS!?NAME`).
- **`fk_gm_m2d1/2.paz/ver1..9_title.char`**: En `edit_ver_title_char`, el panel `(x0=34, x1=242)` tiene centro en `x=138`, pero el texto se centra en `width // 2 = 128`, haciendo que la **`G` de `GANBARIDE` sobresalga del borde izquierdo del marco**. Centrar ambos en `x=128` (p. ej. `x0=20, x1=236`).
- **`fk_tuto00.paz/tut_D00.scr`**: Usa 10 líneas y la última (`CONTROLS NOW!`) toca el borde inferior `y=192`; compactar a ≤9 líneas con margen superior de 1 tile.
- **`tools/nds_translate/menu_edit.py` (higiene):** `BUTTON3D_LINES` (líneas 73 y 138) y `_nitro_ink_width` (líneas 410 y 1043) están definidos por duplicado.

---

## 3. Auditoría de assets NO cubiertos

| Archivo / Miembro | Formato real NDS | ¿Japonés visible? | Clasificación | ¿Editable in-place? | Prioridad / Acción |
|---|---|---|---|---|---|
| **`fk_gm_m2d.paz/select2D.char`** (+ `select2D.spr2d`) | 4bpp tiled 256×256 | **Sí**: `Ⓑ もどる`, `第1弾..第9弾`, `システムは9だんです`, `セットされて…` (pantalla de selección de Freeride) | **UI traducible** | **Sí** | **P1 — Traducir** |
| **`fk_cmpscan.paz/CF_scan01.char`** | 4bpp tiled 256×256 | **Sí**: `スライドして カードスキャン!` | **UI traducible** | **Sí** | **P1 — Traducir** |
| **`pictwatch.paz/photoview.tex`** | 4bpp 256×256 (16 bancos) | **Sí**: `みる もどる スライドショー`, `まだ見ることができない`, `Ⓑ もどる` | **UI traducible** | **Sí** | **P1 — Traducir** |
| **`dm_eff_demo_new.paz/new_ver.tex`** (+ `.spr3d`) | 4bpp 256×64 | **Sí**: `ガンバライド 第[1-9]弾 稼働開始` (desbloqueo de nueva versión) | **UI traducible** | **Sí** | **P1 — Traducir** |
| **`btl_MAIN.paz/sc040_09_00.tex`** y **`sc040_09_02.tex`** | 4bpp 128×64 y 4bpp 256×32 | **Sí (HUD en cada batalla)**: `チームタイリョク` y `ライドパワー` | **UI traducible** | **Sí** | **P1 — Traducir** (`TEAM STAMINA` / `RIDE POWER`) |
| **`ycard.paz/card_tradewin.tex`** | **A3I5 128×256** (`flags=1`, 8 col) | **Sí**: `もっていない カード`, `あいてのカード`, `じぶんのカード` | **UI traducible** | **Sí** (con soporte A3I5 en `tex.py`) | **P1 — Traducir** |
| **`ent_*.paz/SKL_*.tex`** (455 archivos) | 4bpp 256×64, 16 colores | **Sí (popups de combate)**: nombre de Rider Skill + efecto de stats (`なかまのボウギョ・ひっさつ+200`, etc.) | **UI traducible** | **Sí** (idéntico a `*_NL.tex`) | **P2 — Traducir en lote** (cruzando con `CardComment.bin` / `translations.jsonl`) |
| **`CAD_*.paz/*_HCN.tex`** (705 / 197 únicos) + **`pictwatch.paz/*_HCN.tex`** (67) | 4bpp 256×16 | **Sí**: cabecera con nombre de Rider/Carta en Binder, Escaneo y Model Viewer | **UI traducible** | **Sí** | **P2 — Traducir en lote** (reusar `RIDER_NAME_LABELS` + nombres de Special Cards) |
| **`CAD_*.paz/CAD_*_FAR*.tex`** (589 / 177 únicos), **`RSK_*.tex`** (581), **`SPD_*_SUB.tex`** (125) | 4bpp 256×32 | **Sí**: nombres de Finisher, Rider Skill y subtítulo de Special Card | **UI traducible** | **Sí** | **P2 — Traducir en lote** |
| **`sp_*.paz/sp_*.tex`** (125 archivos) | 8bpp 128×256 | **Sí (mitad inferior)**: título + descripción del efecto de Special Card sobre fondo blanco | Híbrido (arriba emblema EN / abajo texto JP legible) | **Sí** | **P2/P3 — Opcional** (solo zona inferior sobre blanco) |
| **`staff_roll.paz/sr_font1..3.char`** (+ `SR00.spr2d`) | 4bpp tiled 256×256 | **Sí**: créditos finales completos | **UI traducible** | **Sí** | **P3 — Opcional** |
| `staff_roll.paz/SR00.tex`, `SR02.tex`, `sc040_00_00.tex`, `GM*` | A5I3 32×32, 4bpp 8×64, 4bpp 256×64, copias de `fk_gm_01` | No (efectos, iconos de armas, mueble 3D) | Arte/iconos | N/A | **No requiere cambio** |
| `fk_gm_01..09.paz/GM00_01..09.tex`, `GM01..09_00/01.tex` | TEX4x4 128×256, 8bpp 256×256, A3I5 16×16 | Solo microtexto ~2–4px en pósters del mueble arcade 3D | Arte/prop 3D | Difícil (TEX4x4) | **No requiere cambio** (documentar) |
| `dm_dan1..9.paz/newVer01..09.tex` | 8bpp 64×64 | Logo estilizado `ガンバライド` (~6px) sobre key-art | Arte/logo | Sí | **No requiere cambio** (corregir doc: sí es bitmap 8bpp 64×64) |
| `CAD_*.paz/CAD_*.tex` (705) y `yttl1.paz/title_card.tex` | 8bpp 128×128 / 256×256 | Texto impreso ~3–5px en escaneo de cartas físicas | Arte impreso de carta | N/A | **No requiere cambio** |
| `yttl2.paz` (`logo_bng`, `logo_Mobiclip`, `nintendo_logo`, `logo_bandai`, `logo_natsume`) | 8bpp/4bpp/char | **No** — los 5 ya están 100% en inglés | Logos de marca | N/A | **No requiere cambio** |
| `btl_MAIN.paz/sc040_09_01.tex` | 4bpp 128×32 | Solo emblemas de atributo `力`/`速`/`技` | Iconos | N/A | **No requiere cambio** |

---

## 4. Plan de ejecución recomendado

### Fase A — P0 (bloqueantes obligatorios antes de cualquier release)
1. Corregir `translate.py` para procesar la unión de `file_id` de `patches.json` y `texture-patches.json` (181+ `.paz`, 0 parches descartados).
2. Corregir `tools/nds_translate/tex.py` para usar la geometría real NDS (`width = 8 << fmt`, `height = 8 << fmt2`, `flags=1/3/4/6`) preservando compatibilidad con `.char` (`fmt=256`), `adv_font.tex` y `card_font.tex`.
3. Corregir los editores rotos por dimensiones:
   - `edit_rider_bst` → **128×32 4bpp** (y evitar mapear tinta al índice 0 transparente en `ACC00/ACC01`).
   - `edit_ttl_logo0` → **256×128 8bpp** (sin solapamiento entre líneas).
   - `edit_freeride_cardget_bg` → **256×256 8bpp** (`CARD OUTLET` / `CARD SLOT`).

### Fase B — P1 (regresiones + 6 pantallas UI faltantes)
4. Corregir todas las malas traducciones y regresiones de la Sección 2.1 y 2.2 (`DEN04`, `ZER01`, `title_under1.char`, `story_scr4..9/11`, `story_scr0.char`, `story_spr0.char`, `strategy.char`, `story_photo0.tex`, `CF_scanUP01.tex`, `spotname01.tex`, `story_map0.tex`, `ver1..9_title.char`, `menu_card.tex`, `menu_card2.tex`, `mes_scan.tex`, `button3D.tex`, `select3D.tex`, `mmenu_under0.tex`, `tut_D00.scr`, limpiar duplicados en `menu_edit.py`).
5. Añadir editores in-place para las 6 pantallas/HUD descubiertas:
   - `fk_gm_m2d.paz/select2D.char`
   - `fk_cmpscan.paz/CF_scan01.char`
   - `pictwatch.paz/photoview.tex`
   - `dm_eff_demo_new.paz/new_ver.tex` (+ `.spr3d` si hace falta ajustar quads)
   - `btl_MAIN.paz/sc040_09_00.tex` y `btl_MAIN.paz/sc040_09_02.tex`
   - `ycard.paz/card_tradewin.tex` (A3I5)
6. Regenerar `data/ganbaride/texture-patches.json`, reconstruir la ROM con `python translate.py`, verificar que el 100% de los parches de textura están aplicados en la ROM de salida, generar previews PNG de verificación y ejecutar `python -m pytest tests/`.
7. Actualizar `docs/tex-format.md` y `docs/texture-report.md` eliminando afirmaciones falsas (`card_tradewin`, `menu_card2`, `newVer*.tex`).

### Fase C — P2 (change posterior dedicado a banners dinámicos de cartas/skills)
8. Traducir en lote `ent_*.paz/SKL_*.tex` (455), `CAD_*.paz/*_HCN.tex` + `pictwatch.paz/*_HCN.tex`, `CAD_*_FAR*.tex`, `RSK_*.tex`, `SPD_*_SUB.tex`, y evaluar `sp_*.tex` (mitad inferior) y `staff_roll.paz/sr_font1..3.char`.
