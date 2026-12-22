# rom-injection

## Purpose

Define los requisitos de inyección same-byte-length en registros de texto, recompresión LZS, reconstrucción compacta del ADD y parcheo crudo de la ROM de Ganbaride mediante FAT/header.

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

### Requirement: Recompresión LZS, ADD compacto y parcheo crudo por FAT

El sistema SHALL descomprimir cada `.paz` (`LZS\0` → `add\0`), recompilar el contenido modificado y
validar el roundtrip `decompress(compress(x)) == x`. Para miembros que cambian de tamaño SHALL
reconstruir el área de datos del ADD de forma compacta (reubicando los miembros posteriores con
alineación de 16 bytes, actualizando offsets/tamaños y el tamaño total del ADD) en lugar de
duplicar el miembro anterior. El PAZ parcheado SHALL escribirse mediante parcheo crudo por FAT
(in-place si entra en su slot; si crece, en hueco libre después del mayor `end` del FAT o al final),
actualizando la entrada FAT correspondiente y nunca usando `ndspy.saveToFile`.

#### Scenario: Roundtrip fallido

- **WHEN** la recompresión de un `.paz` no reproduce el contenido descomprimido
- **THEN** la inyección aborta sin aceptar el PAZ modificado

#### Scenario: Miembro recomprimido más grande

- **WHEN** el miembro recompreso excede el tamaño disponible en el slot original
- **THEN** el sistema reubica el PAZ, actualiza la FAT y verifica que el archivo resultante siga
  siendo decodificable

### Requirement: Cabecera y tamaño de salida de la ROM

Cuando la ROM cambia de tamaño o capacidad, el sistema SHALL actualizar la capacidad del
dispositivo (`0x14`), el tamaño usado (`0x80`) y el CRC-16/ARC de cabecera (`0x15E`). La salida final
SHALL conservar un tamaño válido de 128 MB con padding, y el reporte SHALL declarar el tamaño real
escrito.

#### Scenario: Tamaño consistente

- **WHEN** se genera la ROM final
- **THEN** el tamaño en disco coincide con el declarado en el reporte y con el header del ROM

#### Scenario: Crecimiento de ROM

- **WHEN** un PAZ se reubica o la ROM se extiende durante el parcheo
- **THEN** la capacidad, el tamaño usado y el CRC de cabecera quedan actualizados y válidos para
  el emulador/flashcart
