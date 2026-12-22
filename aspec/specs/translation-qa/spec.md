# translation-qa

## Purpose

Define los requisitos de reporte de cobertura, validación estructural automatizada de la ROM generada y evidencia de verificación manual en emulador, incluyendo la política de releases untested.

## Requirements

### Requirement: Reporte de cobertura por miembro, historia y UI

El sistema SHALL emitir reportes que indiquen cobertura de strings por miembro (únicos, copias y
estado), cobertura de historia por bloques/páginas/pantallas/glifos (`4 884` bloques, `12 277`
pantallas) y los parches de textura aplicados/esperados. El modo estricto SHALL fallar si hay
strings faltantes, overflows, non-ASCII, errores de archivo o errores de historia/patch de textura.

#### Scenario: Cobertura incompleta

- **WHEN** existe al menos un string `draft`, falta una traducción de historia o un parche de
  textura no se aplica
- **THEN** el modo estricto falla y el reporte detalla los pendientes

#### Scenario: Cobertura completa

- **WHEN** todos los strings, bloques de historia y parches de textura están completos
- **THEN** el reporte se marca como completo con 0 missing/overflows/non-ASCII y se adjunta al
  release

### Requirement: Validación estructural de la ROM generada

La validación SHALL comprobar roundtrip de LZS/ADD, integridad de la tabla ADD y FAT, prefijos y
marcadores intactos, alineación de instrucciones/trampolines `0x0003`, compilación canónica de la
historia, cobertura de glifos ASCII y tamaño/header de la ROM. SHALL cubrir el patcheo con tests
sintéticos y un build estricto reproducible byte a byte con SHA-1 documentado.

#### Scenario: Cambio fuera del manifiesto o colisión

- **WHEN** el diff o la validación detecta cambios fuera de los rangos declarados, un marcador
  roto, un target interior pisado o un trampolín inválido
- **THEN** la validación falla y se reporta la dirección/rango inesperado

#### Scenario: Validación completa

- **WHEN** todas las comprobaciones y la suite `python -m pytest tests/` pasan
- **THEN** se emite un reporte de validación con los conteos y el SHA-1 de la ROM final

### Requirement: Evidencia de emulador y estado de release

La evidencia de emulación SHALL registrar qué se recorrió manualmente (prólogo, transición a
escenas de historia, menús, batallas y guardado). Mientras la pasada manual completa no esté
terminada, el release SHALL publicarse como prerelease/untested y documentar explícitamente el
alcance verificado y los pendientes; no SHALL declararse completo ni estable.

#### Scenario: Verificación parcial documentada

- **WHEN** solo se verificó una parte del juego (por ejemplo prólogo + transición a DOLL)
- **THEN** el release se marca como untested con el alcance verificado y la checklist pendiente

#### Scenario: Cero comprobantes de emulador

- **WHEN** una pantalla no pudo verificarse en melonDS/dispositivo
- **THEN** se documenta como pendiente con el motivo y no se declara el change o release como
  completamente validado

#### Scenario: Cierre completo

- **WHEN** se recorre en emulador/dispositivo el título, menús principales, HUD de batalla,
  guardado y una escena de historia en inglés
- **THEN** se adjuntan las capturas/evidencia y se puede retirar la marca untested
