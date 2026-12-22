# ui-graphics-translation

## Purpose

Define los requisitos de decodificación de texturas `tex\0` con geometría NDS real y tilemaps `.scr`/`.char`, catalogación y redibujado de etiquetas de UI respetando celdas OAM/UV, y evidencia visual de pantallas traducidas.

## Requirements

### Requirement: Decodificación de texturas `tex\0` con geometría NDS real

El sistema SHALL decodificar los assets `tex\0` interpretando los campos reales de GPU NDS:
`flags` (`1`=A3I5, `2`=2bpp, `3`=4bpp, `4`=8bpp, `6`=A5I3), `width = 8 << fmt`,
`height = 8 << fmt2`, tamaño de paleta, layout de bank/paleta y bloque de texels; SHALL preservar
las excepciones legacy `.char` (`fmt=256`) y `adv_font.tex`/`card_font.tex` (`fmt=6`), y SHALL
exponer el canal alfa (`alpha_at`) para A3I5/A5I3. También SHALL decodificar tilemaps `.scr`/`.char`
a imágenes inspeccionables.

#### Scenario: Decode de un atlas de menú

- **WHEN** se decodifica `menu_card.tex` con la geometría real del header
- **THEN** la imagen resultante muestra el contenido correcto sin ruido evidente y puede
  re-encodearse

#### Scenario: Roundtrip de textura sin edición

- **WHEN** se decodifica y re-encodea un atlas sin cambios
- **THEN** los bytes del bloque de textura son idénticos a los originales

#### Scenario: Textura con canal alfa

- **WHEN** se decodifica una textura A3I5/A5I3 (por ejemplo `card_tradewin.tex`)
- **THEN** los píxeles con alfa 0/parcial se preservan al componer o guardar imágenes

### Requirement: Catálogo de etiquetas de UI

El sistema SHALL mantener un catálogo que asocie cada pantalla de menú con sus assets, sus
etiquetas visibles y la región de píxeles ocupada por cada etiqueta.

#### Scenario: Pantalla catalogada

- **WHEN** se agrega una pantalla al catálogo
- **THEN** el catálogo registra asset, coordenadas de la etiqueta, tamaño disponible y texto destino

#### Scenario: Etiqueta sin espacio suficiente

- **WHEN** la traducción no entra en la región disponible
- **THEN** la etiqueta se marca como pendiente y se documenta la limitación; no se rompe el atlas

### Requirement: Reemplazo de texto en atlas

El sistema SHALL redibujar el texto inglés en la región catalogada, preservando paleta, dimensiones
y tamaño del bloque, y reinsertar el asset en su ADD/LZS.

#### Scenario: Reinsertar un menú traducido

- **WHEN** se reinserta un atlas traducido
- **THEN** el `.paz` resultante descomprime, el ADD se reconstruye y la pantalla muestra el texto en
  inglés en el emulador

#### Scenario: Asset no modificado

- **WHEN** una pantalla no se tradujo
- **THEN** su asset queda byte-idéntico al original

### Requirement: Edición in-place respetando celdas OAM/UV y paletas

El sistema SHALL limitar las ediciones de menús, sprites y tilemaps a los rectángulos reales
definidos por `.spr2d`, `.spr3d` y `.nsbmd`, preservando dígitos, iconos, arte vecino y celdas
protegidas, evitando mapear tinta visible al índice de paleta 0 transparente, manteniendo contraste
con contorno oscuro donde el fondo es claro, y emitiendo únicamente byte diffs dentro del miembro
afectado.

#### Scenario: Sprite compuesto con celdas protegidas

- **WHEN** se traduce una pantalla cuyos records OAM referencian dígitos/iconos individuales
- **THEN** solo se redibujan las etiquetas dentro de sus celdas y los dígitos/iconos quedan intactos

#### Scenario: Atributo o icono en la región de texto

- **WHEN** una región contiene iconos de atributo o sprites de UI compartidos
- **THEN** el editor reduce el rectángulo de texto para no pisar esos píxeles y mantiene la
  legibilidad del texto

### Requirement: Traducción de rótulos de menú y pantallas de UI

El sistema SHALL redibujar el texto inglés en los atlas `tex\0`, `.char` y `.scr` traducidos,
conservando paleta, dimensiones y tamaño del bloque, y reinsertarlos en su ADD/LZS con verificación
de roundtrip.

#### Scenario: Atlas y records traducidos

- **WHEN** se aplica `ganbaride-menu-build` a la ROM soportada
- **THEN** se generan los patches de textura y sprites sin missing ni overflows y la composición de
  los records muestra el texto en inglés

#### Scenario: Pantalla sin texto editable

- **WHEN** un asset contiene solo fondo, arte, dígitos o una fuente de caracteres
- **THEN** el asset queda byte-idéntico al original y se documenta como no editable

### Requirement: Traducción de pantallas de ayuda de load/save y modos

El sistema SHALL reescribir en inglés los tilemaps `.scr` de ayuda de historia/load-save y modos
(`story_scr4..9.scr`, `story_scr11.scr`) usando glifos ASCII colocados en la zona de glifos de
`story_scr0.char`, preservando las pantallas de fondo que referencian tiles < 512.

#### Scenario: Menús de datos y modos en inglés

- **WHEN** se aplica `ganbaride-menu-build` y se reconstruye la ROM soportada
- **THEN** las pantallas `story_scr4..9` y `story_scr11` muestran sus instrucciones en inglés, sin
  texto japonés visible y con las copias de `story_scr0.char` sincronizadas en `yttl1`, `adv_cmn0`
  y `adv_cmn1`

#### Scenario: Fondos de historia intactos

- **WHEN** se reescribe la zona de glifos de `story_scr0.char`
- **THEN** las pantallas que solo usan tiles < 512 (`story_scr0/1/2/3/10`) renderizan sin cambios

### Requirement: Traducción de la pantalla de stats del jugador

El sistema SHALL redibujar en inglés los rótulos de `story_spr0.char` (`カレンダー カード`,
`タイプ`, `なまえ`, `コウゲキ`, `スタミナ`, `ボウギョ`, `コスト`, `ヒッサツ`,
`つぎのレベル` y el nombre de ejemplo) preservando el arte, las cajas, los dígitos, retratos y el
tamaño del bloque en todas sus copias.

#### Scenario: Stats del jugador en inglés

- **WHEN** se abre la pantalla de stats del jugador en la ROM reconstruida
- **THEN** los rótulos y el nombre de ejemplo se muestran en inglés y el resto de la interfaz y
  retratos permanece intacto

### Requirement: Traducción de HUD de batalla, respaldo y pantalla de foto

El sistema SHALL redibujar en inglés el texto japonés de `strategy.char`, `vs_font.char`,
`menu_lump.char`, `vs2p_info0.char`, `backup.tex` y `story_photo0.tex`, conservando paleta,
dimensiones y tamaño de bloque.

#### Scenario: Batalla y errores de guardado en inglés

- **WHEN** se aplican los patches de textura sobre la ROM original
- **THEN** las etiquetas de táctica, stats, mensajes de conexión, `backup.tex` y el botón de
  `story_photo0.tex` se renderizan en inglés sin alterar dígitos, iconos ni cajas

### Requirement: Traducción de rótulos de título y nombres de rider

El sistema SHALL traducir el subtítulo de título (`title_under1.char` → `TOUCH TO START!`) y las
etiquetas de nombre de rider editables (`ent_*_NL.tex`, `stt_*_bst.tex`) con nombres oficiales en
inglés, y SHALL documentar como limitación cualquier asset que no pueda editarse con garantías. El
logo principal `yttl1.paz/ttl_logo0.tex` SHALL conservarse como arte de marca original por
preferencia del usuario.

#### Scenario: Título y nombres en inglés

- **WHEN** se aplica el build completo a la ROM soportada
- **THEN** el subtítulo de título y las etiquetas de nombre traducidas se muestran en inglés, el
  logo principal conserva el arte original y las limitaciones o assets no editables quedan
  documentados en el reporte

### Requirement: Evidencia visual de pantallas traducidas

La entrega SHALL documentar las pantallas y texturas traducidas junto con el reporte de bytes,
previews antes/después con la geometría real y composición de records, y SHALL conservar como
pendientes explícitas las verificaciones que requieran emulador.

#### Scenario: Cierre sin emulador

- **WHEN** no hay emulador disponible para la pasada visual
- **THEN** el reporte documenta las pantallas verificadas por composición de records y deja la
  captura de emulador como pendiente

#### Scenario: Estado de release untested

- **WHEN** solo existe verificación parcial en emulador o previews de textura
- **THEN** el release se marca como untested y se listan las pantallas pendientes de confirmación
  manual
