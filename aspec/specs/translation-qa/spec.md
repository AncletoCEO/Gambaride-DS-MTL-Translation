# translation-qa

## Purpose

Define los requisitos de reporte de cobertura, validación estructural de la ROM generada y evidencia de verificación en emulador.

## Requirements

### Requirement: Reporte de cobertura por miembro y pantalla

El sistema SHALL emitir un reporte que indique, por miembro de texto y por pantalla de UI, cuántos
strings están traducidos, cuántos quedan `draft` y cuántos se justificaron como `skip`.

#### Scenario: Cobertura incompleta

- **WHEN** existe al menos un string `draft` al generar la ROM
- **THEN** el modo estricto falla y el reporte detalla los pendientes

#### Scenario: Cobertura completa

- **WHEN** todos los strings están traducidos o justificados
- **THEN** el reporte se marca como completo y se adjunta al release

### Requirement: Validación estructural de la ROM generada

La validación SHALL comprobar roundtrip de LZS/ADD, diff limitado al manifiesto, prefijos/marcadores
intactos, ausencia de solapamientos y tamaño/header correctos.

#### Scenario: Cambio fuera del manifiesto

- **WHEN** el diff byte a byte detecta cambios fuera de los rangos declarados
- **THEN** la validación falla y se reporta el rango inesperado

#### Scenario: Validación completa

- **WHEN** todas las comprobaciones pasan
- **THEN** se emite un reporte de validación con los conteos y el SHA-1 de la ROM final

### Requirement: Evidencia de emulador

La entrega SHALL incluir evidencia visual de que arrancan y se ven en inglés el título, los menús
principales y una escena de historia.

#### Scenario: Checklist de emulador

- **WHEN** se cierra el change
- **THEN** existen capturas del título, menú principal, menú de batalla/deck, opciones y una escena
  de historia con el texto en inglés

#### Scenario: Pantalla no verificada

- **WHEN** una pantalla no pudo verificarse
- **THEN** se documenta como pendiente con el motivo, y no se declara el change como completo
