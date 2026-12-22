# story-font

## Purpose

Define los requisitos del parche de fuente de historia (`adv_font.bin`/`adv_font.tex`) para soportar minúsculas curadas, espacio, puntuación reciclada y códigos ASCII de 1 byte en el renderer de historia, además del mapeo full-width heredado de `textfmt`.

## Requirements

### Requirement: Tabla y atlas de fuente de historia

El sistema SHALL mantener en ambas copias `adv_cmn0.paz` y `adv_cmn1.paz` el par
`adv_font.bin`/`adv_font.tex`: tabla de 512 entradas organizada en 32×16 con bloques de 32 códigos
y relleno de 4 bytes, y atlas 4bpp 512×256 con paleta al inicio, celdas 16×16 y niveles de sombra
por nibble (0 fondo, 1 contorno, 12/13 antialias, 15 relleno).

#### Scenario: Layout de fuente preservado

- **WHEN** se aplica el parche de fuente a la ROM soportada
- **THEN** ambas copias conservan la tabla de 512 entradas y el atlas 4bpp 512×256 sin alterar el
  resto de los glifos japoneses usados por la UI

#### Scenario: Glifo no soportado

- **WHEN** un carácter no tiene glifo en la fuente al compilar la historia
- **THEN** la validación falla y reporta el carácter y la página/bloque afectados

### Requirement: Glifos ASCII 1-byte y minúsculas curadas

El sistema SHALL agregar 85 entradas ASCII imprimibles (`0x20`–`0x7E`) en slots de kanji libres
verificados con códigos de tabla little-endian `[ascii, 0x00]`, usando minúsculas 16×16 curadas y
contorno 4-conectado (`shade_clean`, relleno `15`, contorno `1`) que no cierre huecos. SHALL
conservar las minúsculas full-width `ａ`–`ｚ`, el espacio `U+3000` y la puntuación reciclada para
los registros heredados, y `textfmt.to_fullwidth` SHALL mapear `a`–`z` y `U+3000` a esos glifos.

#### Scenario: Texto de historia ASCII 1-byte

- **WHEN** el compilador de historia emite una línea con caracteres ASCII soportados
- **THEN** cada código de 1 byte se renderiza con el glifo curado correspondiente en el renderer

#### Scenario: Texto mixto heredado full-width

- **WHEN** un registro de `patches.json` contiene minúsculas ASCII o espacios full-width
- **THEN** el payload se codifica con los glifos full-width existentes y conserva la misma longitud
  del registro

#### Scenario: Límite visual del renderer

- **WHEN** se compila una línea de diálogo de historia
- **THEN** la paginación respeta el avance fijo de 16 px por celda con máximo 15 celdas por línea y
  2 líneas por pantalla
