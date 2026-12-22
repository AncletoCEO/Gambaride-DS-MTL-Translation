# story-dialogue-capacity

## Purpose

Define los requisitos de expansión de diálogos en los miembros `adt_*.bin` de Ganbaride, la integración del override editorial, la compactación ADD/PAZ, la fuente ASCII de 1 byte y la validación estructural y en emulador.

## Requirements

### Requirement: Expansión ADT con trampolines 0x0003 y offsets estables

El sistema SHALL compilar cada bloque de diálogo (`0x6001(2, speaker)`…`0x6001(4, 0)`) y
reemplazarlo in-place por un trampolín relativo `0x0003` hacia el código compilado, sin desplazar
ningún offset existente del miembro. El código compilado SHALL empaquetarse en los bytes muertos
posteriores al salto inicial de cada bloque (best-fit decreasing) y solo el excedente SHALL
agregarse al final del miembro. Los bloques con targets interiores SHALL conservar sus bytes
originales después de los primeros 8 bytes, los bloques impuros con prefijo no-dialogue SHALL
preservar el prefijo byte a byte, y el parser SHALL fallar explícitamente ante opcodes
desconocidos o bytes huérfanos.

#### Scenario: Expansión de un bloque de diálogo

- **WHEN** un bloque de diálogo se reemplaza por una traducción más larga
- **THEN** el miembro ADT conserva todos los offsets y punteros originales, el trampolín apunta
  al código compilado y el salto de retorno apunta al fin original del bloque

#### Scenario: Bloque con targets interiores

- **WHEN** un bloque tiene referencias interiores desde otros opcodes (por ejemplo `0x6400`)
- **THEN** sus bytes posteriores al salto inicial permanecen intactos y el código compilado se
  ubica en otra zona del miembro

#### Scenario: Opcode no reconocido o bloque mixto

- **WHEN** el parser encuentra un opcode no catalogado o un bloque impuro no compatible con prefijo
- **THEN** la operación falla y reporta la dirección/opcode sin modificar la ROM

### Requirement: Compactación de ADD, crecimiento y reconstrucción de PAZ/LZS

El sistema SHALL reemplazar un miembro `adt_*.bin` reconstruyendo el área de datos del ADD en
lugar de duplicar el miembro viejo: SHALL reubicar los miembros posteriores con alineación de 16
bytes, actualizar los offsets/tamaños de la tabla y el tamaño total del ADD, recomprimir el PAZ
con roundtrip LZS verificado y actualizar la FAT y el header de la ROM cuando el archivo crezca.
SHALL usar parcheo crudo por FAT (in-place si entra, o en hueco libre después del mayor `end` del
FAT / append) y nunca `ndspy.saveToFile`.

#### Scenario: Miembro ADT más grande que el original

- **WHEN** el repacker produce un miembro `adt_*.bin` de mayor tamaño
- **THEN** el ADD reconstruido ubica correctamente todos los miembros, LZS descomprime al mismo
  contenido y la ROM resultante arranca con el FS y el header válidos

#### Scenario: Roundtrip LZS fallido

- **WHEN** la recompresión de un PAZ no reproduce el contenido descomprimido
- **THEN** la construcción aborta sin aceptar el PAZ modificado

### Requirement: Paginación 15×2 y compilación desde el override editorial sin pérdida

El sistema SHALL compilar los diálogos desde `data/ganbaride/story-edited.jsonl` (derivado de
`out/story-review/story_edited_en.md` y validado contra `story_pages.jsonl`), usando clave primaria
`(member, offset)`. La paginación SHALL respetar 15 celdas × 2 líneas por pantalla, emitir
`0x6001(2, speaker)` para abrir, `0x6001(0, 0)` para salto de línea, `0x6001(1, 0)` entre pantallas
y `0x6001(4, 0)` para cerrar, y SHALL generar payloads ASCII terminados en NUL sin NUL internos y
alineados a 4 bytes. SHALL fallar si falta una entrada del override o si el roundtrip canónico del
texto compilado no coincide con el inglés esperado.

#### Scenario: Página que antes desbordaba

- **WHEN** se compila una página cuyo inglés excedía el presupuesto japonés original
- **THEN** la página se distribuye completa en pantallas de hasta 15×2 sin perder texto al final

#### Scenario: Override incompleto

- **WHEN** falta una traducción para un bloque en `(member, offset)`
- **THEN** la compilación falla explícitamente en vez de recurrir silenciosamente a otra fuente

### Requirement: Glifos ASCII 1-byte validados contra la fuente

El sistema SHALL codificar los textos de historia con códigos ASCII de 1 byte soportados por la
tabla de `adv_font.bin` (`[ascii, 0x00]`), SHALL validar cada carácter contra la fuente parcheada
y SHALL reportar 0 glifos faltantes en el build completo.

#### Scenario: Carácter sin glifo

- **WHEN** una traducción contiene un carácter fuera del conjunto ASCII soportado
- **THEN** la validación falla reportando página, miembro y carácter

### Requirement: Validación estructural y evidencia en emulador

La validación SHALL cubrir roundtrip de ADD/LZS, verificación de trampolines y retornos, tests
sintéticos del compilador y del parcheo, build estricto sin missing/overflows/non-ASCII/errores de
historia y evidencia de ejecución en melonDS o dispositivo del prólogo y de al menos una escena de
historia posterior. Mientras la pasada manual completa esté pendiente, el release SHALL marcarse
como no testeado y documentar el alcance verificado.

#### Scenario: Build completo

- **WHEN** se ejecuta `python -m pytest tests/` y `translate.py --strict`
- **THEN** todos los tests pasan, el reporte indica 0 missing/overflows/non-ASCII y la ROM final
  coincide byte a byte con el build de referencia

#### Scenario: Verificación en dispositivo

- **WHEN** se prueba la ROM en melonDS o en el dispositivo vía SFTP
- **THEN** el prólogo y una escena posterior muestran el texto expandido sin cortes ni pantallas
  negras y las páginas originales no presentan regresiones
