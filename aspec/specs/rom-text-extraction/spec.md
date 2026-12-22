# rom-text-extraction

## Purpose

Define los requisitos de extracción de scripts de historia `adt_*`, parseo estricto del bytecode ADT, generación del manifiesto de cobertura y validación del índice/override de páginas de Ganbaride.

## Requirements

### Requirement: Extracción de scripts de historia `adt_*`

El sistema SHALL extraer el texto de los miembros `adt_*.bin` y `adt_pg.bin` de los `.paz`
correspondientes, reconociendo el marcador `60 FE FE` y el terminador `0x00` de cada registro.

#### Scenario: Registro con marcador y terminador

- **WHEN** el escáner recorre un miembro `adt_*` y encuentra `60 FE FE` seguido de bytes Shift-JIS
  válidos y un `0x00`
- **THEN** emite un string con su offset absoluto en el miembro, offset del marcador, longitud en
  bytes y longitud del texto

#### Scenario: Registro con bytes de control o binario

- **WHEN** un tramo candidato contiene bytes de control o no decodifica completamente como
  Shift-JIS imprimible
- **THEN** se rechaza como falso positivo/binario y no se emite un string

#### Scenario: Falso positivo gráfico

- **WHEN** un miembro contiene bytes que parecen Shift-JIS pero pertenecen a un asset no textual
- **THEN** no se emite ningún string para ese rango

### Requirement: Parseo estricto del bytecode ADT

El sistema SHALL parsear el stream de instrucciones ADT (`[opcode u16][FE FE]`) desde el primer
opcode hasta el final del miembro con longitudes fijas y variables, SHALL fallar ante opcodes
desconocidos, tamaños inválidos o bytes huérfanos, y SHALL recolectar los targets referenciados por
punteros absolutos, PC-relativos, auto-relativos y tablas. SHALL identificar los bloques de diálogo
`0x6001(2, speaker)`…`0x6001(4, 0)` con sus instrucciones interiores.

#### Scenario: Parseo completo de los 25 ADT

- **WHEN** se parsea cada miembro `adt_*.bin`
- **THEN** el stream completo se consume sin bytes huérfanos y se obtienen los bloques de diálogo y
  sus targets interiores

#### Scenario: Opcode desconocido o stream inválido

- **WHEN** aparece una palabra `opcode` no catalogada o un tamaño inválido
- **THEN** el parser lanza un error indicando offset y opcode en lugar de continuar a ciegas

#### Scenario: Bloque mixto

- **WHEN** un bloque de diálogo contiene opcodes no-dialogue
- **THEN** el parser los reporta como impuros y permite preservar un prefijo compatible byte a byte

### Requirement: Manifiesto de extracción con cobertura

El manifiesto SHALL registrar por string el miembro, el formato (`marker+nul`), la longitud
disponible y el hash `tm_key`, y por miembro el total de strings.

#### Scenario: Conteo por miembro

- **WHEN** se ejecuta la extracción sobre la ROM soportada
- **THEN** el reporte lista cada miembro de texto con su cantidad de strings y el total coincide
  con la re-extracción de la ROM generada

#### Scenario: Deduplicación

- **WHEN** dos registros tienen el mismo texto
- **THEN** comparten `tm_key` y se traducen una sola vez, replicando el resultado en todas las
  posiciones

### Requirement: Índice de páginas de historia y override editorial

El sistema SHALL exportar un índice de páginas de historia por `(member, offset)` con `id`
(`P0001`–`P4884`), `speaker`, texto japonés e inglés, y SHALL validar estrictamente el Markdown
editado `### P####` + una línea contra ese índice, la tabla de glifos ASCII soportada y la
compilación canónica de cada página. SHALL escribir el override versionable
`data/ganbaride/story-edited.jsonl` con metadatos de layout (`block_end`, `pure`, `prefix`,
`preserve_interior`) y conteos por miembro, y SHALL fallar ante páginas faltantes, duplicadas,
desordenadas, caracteres no soportados o roundtrip canónico inválido.

#### Scenario: Exportación e importación 1:1

- **WHEN** se exportan las 4 884 páginas y se valida el Markdown editado contra el índice
- **THEN** la fuente coincide 1:1 en orden e IDs, las 12 277 pantallas compilan y el override se
  escribe con hashes de trazabilidad y backups no destructivos

#### Scenario: Markdown inválido o glifo faltante

- **WHEN** falta una página, se repite un ID o un carácter no está en la tabla ASCII soportada
- **THEN** la importación falla con error de formato/glifo y no reescribe el override
