# rom-text-extraction

## Purpose

Define los requisitos de extracción de scripts de historia `adt_*` y generación del manifiesto de cobertura y deduplicación para la ROM de Ganbaride.

## Requirements

### Requirement: Extracción de scripts de historia `adt_*`

El sistema SHALL extraer el texto de los miembros `adt_*.bin` y `adt_pg.bin` de los `.paz`
correspondientes, reconociendo el marcador `60 FE FE` y el terminador `0x00` de cada registro.

#### Scenario: Registro con marcador y terminador

- **WHEN** el escáner recorre un miembro `adt_*` y encuentra `60 FE FE` seguido de bytes Shift-JIS
  válidos y un `0x00`
- **THEN** emite un string con su offset absoluto en el miembro, offset del marcador, longitud en
  bytes y longitud del texto

#### Scenario: Registro con control codes

- **WHEN** un registro contiene bytes de control entre caracteres válidos
- **THEN** el string se emite con los control codes identificados en `control_tokens` y el texto
  visible separado, sin perder los offsets

#### Scenario: Falso positivo gráfico

- **WHEN** un miembro contiene bytes que parecen Shift-JIS pero pertenecen a un asset no textual
- **THEN** no se emite ningún string para ese rango

### Requirement: Manifiesto de extracción con cobertura

El manifiesto SHALL registrar por string el miembro, el formato (`marker+nul` o
`length-prefixed`), la longitud disponible y el hash `tm_key`, y por miembro el total de strings.

#### Scenario: Conteo por miembro

- **WHEN** se ejecuta la extracción sobre la ROM soportada
- **THEN** el reporte lista cada miembro de texto con su cantidad de strings y el total coincide
  con la re-extracción de la ROM generada

#### Scenario: Deduplicación

- **WHEN** dos registros tienen el mismo texto
- **THEN** comparten `tm_key` y se traducen una sola vez, replicando el resultado en todas las
  posiciones
