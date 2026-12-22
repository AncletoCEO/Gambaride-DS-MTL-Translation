# Proposal: Expansión de caracteres por página en diálogos ADT (Ganbaride)

## Problem

Las páginas de diálogo de historia siguen leyéndose incompletas o cortadas. El renderer imprime
registros inline dentro de los miembros `adt_*.bin`:

```text
[bytecode VM] [00 60 FE FE <texto SJIS> 00 00] [tablas de offsets] [datos]
                    comando de texto, presupuesto fijo alineado a 4 bytes
```

Mediciones sobre las 4,811 páginas extraídas de la ROM:

- **4,605 de 4,811 páginas** exceden el presupuesto japonés original para el inglés.
- Solo **206 páginas** entran sin cambios.
- Promedio por página: **54.26 caracteres ingleses** contra una capacidad de
  **27.16 caracteres full-width** (~2.0x de déficit).

El work-wrap actual (`linefill.py`) parte las oraciones en los presupuestos de cada registro y
descarta palabras cuando no alcanzan, por eso el texto se lee como si faltara contenido. La fuente
ya quedó corregida en el trabajo previo: `adv_font.tex` es un atlas 4bpp 512x256 de celdas 16x16
con paleta al inicio y niveles de sombra por nibble; las minúsculas full-width ya tienen glifos
sombreados válidos.

## Hallazgos que condicionan el diseño

Los registros de texto están embebidos en el bytecode del VM; no hay una tabla de strings aparte
ni prefijo de longitud. Expandir un registro obliga a insertar bytes y desplazar todo el miembro.
El desplazamiento requiere reubicar offsets absolutos que aparecen en:

- Tabla inicial de bloques/escenas asociada a `0x622a` (por ejemplo, 17 offsets en `adt_01.bin`).
- Tablas de punteros a datos/código: `0x621f` (90 valores únicos en `adt_00`), `0x6243`
  (31 valores únicos), `0x6222` (punteros inline, p. ej. `adt_01@0x8bc → 0x8d0/0x8e8`),
  `0x6400` y `0x0004`.
- Los destinos son inicios de instrucción (`… FE FE`) o bloques de datos referenciados.

Un escaneo naíf de “todo u32 que apunte a un inicio de instrucción” **no es seguro**: hay
constantes gráficas que coinciden con offsets válidos. En `adt_00.bin`:

- `0x2000` aparece **743 veces** como flag en `0x6301/0x6303`.
- `0x4118` aparece **652 veces** en `0x6600/0x6608/0x650x`.
- `0x101c` aparece **309 veces** en `0x6302/0x6303`.

El repacker necesita un **esquema de operandos por opcode** y una **tabla de relocación
explícita**, no una heurística sobre palabras de 32 bits.

Además, el pipeline ADD actual solo reemplaza miembros del mismo tamaño
(`add.write_member` rechaza cambios de longitud). Para crecer un `adt_*.bin` hay que reconstruir
la tabla de miembros/offsets del ADD y después recompresión LZS + PAZ; la parte de LZS/PAZ ya
tiene camino de reescritura/append en el pipeline.

## Proposed change

Hacer primero dos pruebas chicas en ROM real antes de construir el repacker completo:

1. **Spike de ASCII de 1 byte en `adv_font`.** Reservar 3–4 slots libres de kanji con códigos
   ASCII de 1 byte y una línea de prueba. Verificar en el dispositivo si el renderer acepta
   códigos de 1 byte y cómo afecta al ancho/línea visible. Si funciona, duplicaría la capacidad
   de bytes sin tocar el bytecode.
2. **Spike de relocación ADT.** Expandir un registro del prólogo (`adt_pg.bin`) en +20 y +40
   bytes, aplicando una tabla de relocación explícita para los operandos/tablas detectados, y
   verificar que la escena continúa y muestra el texto extra.
3. **Repacker ADT (`ganbaride-expand`).** Si el spike 2 funciona, implementar el catálogo de
   opcodes con sus formatos de operandos, reescribir miembros `adt_*.bin` con longitudes
   variables conservando `00` terminadores y alineación a 4 bytes, y actualizar todos los
   offsets absolutos identificados. Soportar crecimiento del miembro ADD + recompresión LZS/PAZ.
4. **Regeneración de traducciones.** Recalcular las páginas desde `mt_cache.json` con los nuevos
   presupuestos y un wrap que no parta palabras ni descarte oraciones; mantener el límite de
   caracteres por línea que permita la caja del renderer.
5. **Fallback documentado.** Si el VM resiste la relocación, evaluar la alternativa ASCII de
   1 byte (si el spike 1 pasó) o, como último recurso, tokens de 2 caracteres por glifo. Medición
   actual de bigram tokens: con 400–460 slots libres el ratio es ~1.93–1.95x y entrarían
   2,684–2,787 / 4,811 páginas, insuficiente para cubrir todo el texto.

## Scope

**In scope**

- `adt_pg.bin` y los 24 miembros `adt_*.bin` (formato, relocación y repacker).
- Crecimiento de miembros ADD y recompresión LZS/PAZ dentro del pipeline existente.
- Spike de códigos ASCII de 1 byte en `adv_font.bin`/`adv_font.tex`.
- Regeneración de traducciones de historia desde `mt_cache.json` y validación de presupuestos.
- Tests unitarios con scripts sintéticos, build de ROM y verificación en dispositivo/emulador.
- Documentación (`docs/ganbaride-adt.md`, `docs/workflow.md`, reportes de build).

**Out of scope**

- Reescribir el motor del juego o agregar opcodes nuevos.
- Texturas de menús/UI ya traducidas fuera de `adv_font`.
- Arte, audio u otros assets ajenos al sistema de texto.
- Sustituir la QA manual de recorrido por tests automáticos sin emulador.

## Risks

| Risk | Mitigation |
|------|------------|
| Faltan punteros absolutos por opcode no catalogado y el VM salta a offsets viejos. | Catálogo de opcodes + tabla de relocación explícita; test de +20/+40 bytes y recorrido de prólogo/escena antes de aplicar en masa. |
| El renderer no acepta códigos ASCII de 1 byte o no envuelve texto como se espera. | Spike 1 aislado con ROM de prueba; medir ancho/línea en dispositivo. Si falla, no tocar el encoder y seguir con repacker. |
| El miembro ADD crece y desalinea la tabla/offsets del archive. | Implementar `add` growth con tests de roundtrip y validar tamaño/CRC de ROM; conservar camino de append de PAZ. |
| Límite visual de caracteres por línea distinto del presupuesto de bytes. | Medir primero; el repacker amplía presupuesto pero la regeneración respeta el máximo visual de la caja. |
| Tokens bigram o atajos ASCII degradan legibilidad. | Solo como fallback medido; preferir repacker si el spike de relocación pasa. |
| Corrupción del VM sin emulador local. | Subir ROMs de prueba por SFTP al dispositivo `banana/roms/nds/`, pedir captura/confirmación y no cerrar hasta recorrer prólogo y una escena. |

## Decisiones

- **memory_key:** `ganbaride/adt-repacker-spikes`
  **Elección:** ejecutar primero los spikes de ASCII 1-byte y relocación de un registro antes de
  implementar el repacker completo.
  **Descartado:** escribir el repacker completo a ciegas o conformarse con el wrap actual.
  **Justificación:** los spikes reducen el riesgo de VM/offset con costo bajo y definen si la
  ganancia viene por `adv_font` o por el bytecode.
  **Refs:** `docs/ganbaride-adt.md`, análisis de `adt_00.bin`, `out/ganbaride-full/mt_cache.json`.
  **Estado:** propuesto

- **memory_key:** `ganbaride/adt-pointer-schema`
  **Elección:** migrar offsets solo mediante esquema de opcodes + tabla de relocación explícita.
  **Descartado:** actualizar cualquier u32 que caiga en un inicio de instrucción.
  **Justificación:** constantes gráficas (`0x2000`, `0x4118`, `0x101c`) coinciden con offsets
  válidos y corromperían el script si se reescriben.
  **Refs:** referencias candidatas por opcode en `adt_00.bin`; tablas `0x621f`, `0x622a`, `0x6243`.
  **Estado:** propuesto

## Success criteria

- Spike 1 documenta si el renderer acepta códigos ASCII de 1 byte y su efecto en el ancho de línea.
- Una ROM de prueba con un registro `adt_pg.bin` expandido +20 y +40 bytes arranca, muestra el
  texto extra y alcanza la siguiente escena en el dispositivo/emulador.
- `ganbaride-expand` reescribe al menos un miembro `adt_*.bin` con longitudes variables y pasa
  tests de roundtrip, alineación y relocación; el build LZS/ADD/PAZ valida sin errores.
- Las traducciones de historia regeneradas desde `mt_cache.json` entran sin overflow lógico en los
  presupuestos expandidos y el prólogo + una escena se leen sin palabras faltantes.
- `pytest tests/` en verde, ROM reconstruida verificada y documentación actualizada.
