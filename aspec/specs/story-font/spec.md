# story-font

## Purpose

Define los requisitos del parche de fuente de historia (`adv_font.bin`/`adv_font.tex`) para soportar minúsculas de ancho completo, glifo de espacio y mapeo en `textfmt`.

## Requirements

### Requirement: Minúsculas de ancho completo y glifo de espacio en la fuente de historia

El sistema SHALL conservar los glifos de minúsculas full-width `ａ`–`ｚ` y el glifo de espacio en
`adv_font.bin`/`adv_font.tex` de ambas copias `adv_cmn`, y `textfmt.to_fullwidth` SHALL mapear
`a`–`z` y `U+3000` a esos glifos.

#### Scenario: Texto mixto en la historia

- **WHEN** una traducción contiene minúsculas ASCII o espacios full-width
- **THEN** el payload se codifica con los glifos full-width existentes y conserva la misma longitud
  del registro

#### Scenario: Glifo no soportado

- **WHEN** un carácter no tiene glifo en la fuente
- **THEN** se descarta o se reemplaza según `textfmt` sin producir cuadrados vacíos
