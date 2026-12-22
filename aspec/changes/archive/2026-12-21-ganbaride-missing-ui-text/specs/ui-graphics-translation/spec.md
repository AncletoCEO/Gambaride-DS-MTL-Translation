## ADDED Requirements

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

El sistema SHALL traducir los rótulos de título (`title_under1.char`, `ttl_logo0.tex`) y las
etiquetas de nombre de rider editables (`ent_*_NL.tex`, `stt_*_bst.tex`), y documentar como
limitación cualquier asset que no pueda editarse con garantías.

#### Scenario: Título y nombres en inglés

- **WHEN** se aplica el build completo a la ROM soportada
- **THEN** el título y las etiquetas de nombre traducidas se muestran en inglés, y las limitaciones
  o assets no editables quedan documentados en el reporte
