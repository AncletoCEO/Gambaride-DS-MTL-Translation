# rom-injection

## Purpose

Define los requisitos de inyección same-byte-length en registros de texto, recompresión LZS, reconstrucción del Nitro FS/ADD y normalización del tamaño de salida de la ROM de Ganbaride.

## Requirements

### Requirement: Inyección same-byte-length en registros terminados en NUL

El inyector SHALL reemplazar únicamente el rango de texto de cada registro, manteniendo el `0x00`
terminador en su offset original y rellenando con `0x20` cuando la traducción sea más corta.

#### Scenario: Traducción más corta

- **WHEN** la traducción en bytes es menor que el texto original
- **THEN** se escribe la traducción, se rellena el resto con `0x20` y el `0x00` permanece en el
  mismo offset

#### Scenario: Overflow

- **WHEN** la traducción en bytes supera el presupuesto del string
- **THEN** el inyector falla sin escribir la ROM y reporta el string, disponible y requerido

#### Scenario: No-op

- **WHEN** se inyectan los textos originales sobre la ROM original
- **THEN** la ROM resultante es byte-idéntica a la original

### Requirement: Recompresión LZS y reconstrucción del ADD

El sistema SHALL recomprimir cada `.paz` modificado, validar el roundtrip `decompress(compress(x))
== x` y reconstruir el Nitro FS con el tamaño de miembro correcto.

#### Scenario: Roundtrip fallido

- **WHEN** la recompresión de un `.paz` no reproduce el contenido descomprimido
- **THEN** la inyección aborta sin escribir la ROM

#### Scenario: Miembro recomprimido más grande

- **WHEN** el miembro recompreso excede el tamaño disponible
- **THEN** el sistema aplica la estrategia definida en el ADD (reescritura del bloque) y verifica
  que el archivo siga siendo decodificable

### Requirement: Normalización del tamaño de salida

La ROM generada SHALL conservar un tamaño válido (padding al tamaño original o a la potencia de dos
superior), y el reporte SHALL declarar el tamaño real escrito.

#### Scenario: Tamaño consistente

- **WHEN** se genera la ROM final
- **THEN** el tamaño en disco coincide con el declarado en el reporte y con el header del ROM

#### Scenario: Tamaño inválido detectado

- **WHEN** el tamaño de salida no es potencia de dos ni el original
- **THEN** la validación falla con un error explícito
