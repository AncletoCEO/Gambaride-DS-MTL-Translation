# story-dialogue-capacity

## Purpose

Define los requisitos de expansión de diálogos en los miembros `adt_*.bin` de Ganbaride, la integración de presupuestos expandidos, la contingencia de glifos ASCII y la validación estructural y en emulador.

## Requirements

### Requirement: Relocación segura de offsets ADT al expandir texto

El sistema SHALL reescribir miembros `adt_*.bin` con registros de texto de longitud variable,
conservando terminadores `00`, alineación a 4 bytes y todos los punteros/offsets absolutos del VM,
y SHALL fallar explícitamente si encuentra un opcode o referencia no catalogada en lugar de aplicar
una relocación heurística.

#### Scenario: Expansión de un registro de diálogo

- **WHEN** un registro `00 60 FE FE <texto> 00` se reemplaza por una traducción más larga
- **THEN** el miembro ADT reconstruido mantiene válidos todos los saltos, tablas de punteros y
  offsets absolutos, y la escena muestra el texto completo sin corromper el flujo del VM

#### Scenario: Offset no reconocido

- **WHEN** el repacker detecta una instrucción o valor de offset que no coincide con el esquema
  catalogado
- **THEN** la operación falla y reporta la dirección/opcode sin modificar la ROM

### Requirement: Crecimiento de miembros ADD y reconstrucción de PAZ/LZS

El sistema SHALL poder crecer un miembro `adt_*.bin` dentro del ADD, reconstruir la tabla de
miembros/offsets del ADD, recomprimir el stream LZS y actualizar el PAZ/FAT, preservando el
roundtrip y el tamaño/header válidos de la ROM.

#### Scenario: Miembro ADT más grande que el original

- **WHEN** el repacker produce un miembro `adt_*.bin` de mayor tamaño
- **THEN** el ADD reconstruido ubica correctamente todos los miembros, LZS descomprime al mismo
  contenido y la ROM resultante arranca con el FS válido

### Requirement: Presupuestos de traducción expandidos sin texto faltante

El sistema SHALL regenerar las páginas de diálogo desde `out/ganbaride-full/mt_cache.json` usando
los presupuestos expandidos del repacker, sin partir palabras ni descartar oraciones, respetando
el límite visual de líneas/página del renderer.

#### Scenario: Página que antes desbordaba

- **WHEN** se regenera una página cuyo inglés excedía el presupuesto japonés original
- **THEN** la página se distribuye completa en los registros/líneas expandidos y no se pierde texto
  al final de la página

### Requirement: Contingencia de densidad de glifos documentada

El sistema SHALL evaluar mediante ROM de prueba si el renderer acepta códigos ASCII de 1 byte
reciclando slots japoneses sin uso; SHALL registrar el resultado y SHALL usar esa vía solo si la
prueba confirma que los códigos se renderizan correctamente y respetan el layout visible.

#### Scenario: Renderer acepta ASCII de 1 byte

- **WHEN** la ROM de prueba con glifos ASCII en slots libres muestra los caracteres correctos en
  melonDS/dispositivo
- **THEN** se documenta la ganancia de capacidad y se decide si reemplaza o complementa al
  repacker ADT

#### Scenario: Renderer rechaza ASCII de 1 byte

- **WHEN** la ROM de prueba muestra glifos faltantes o incorrectos con códigos de 1 byte
- **THEN** la vía se descarta, se registra la evidencia y el encoder continúa usando códigos
  full-width de 2 bytes

### Requirement: Validación estructural y evidencia en emulador

La validación SHALL cubrir roundtrip de ADD/LZS, verificación de offsets/marcadores, tests
sintéticos del repacker, build estricto sin missing/overflows/non-ASCII y evidencia de ejecución en
melonDS/dispositivo del prólogo expandido y al menos una escena de historia.

#### Scenario: Build completo

- **WHEN** se ejecuta `python -m pytest tests/` y `translate.py --strict`
- **THEN** todos los tests pasan, el reporte indica 0 missing/overflows/non-ASCII y los miembros
  sin cambios mantienen su SHA-1

#### Scenario: Verificación en dispositivo

- **WHEN** se prueba la ROM en melonDS o en el dispositivo vía SFTP
- **THEN** el prólogo y una escena muestran el texto expandido sin cortes y las páginas originales
  no presentan regresiones
