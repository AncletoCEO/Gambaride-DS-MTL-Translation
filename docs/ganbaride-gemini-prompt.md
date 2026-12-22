# Prompt para Gemini — consulta técnica Ganbaride NDS

Te paso un informe técnico de un proyecto de traducción/modding de una ROM de Nintendo DS
(*Kamen Rider Battle: Ganbaride Card Battle Taisen*). Necesito que actúes como arquitecto/investigador
senior de ROM hacking y me des un plan concreto, priorizado y con pseudocódigo cuando aplique.
Respondé en español y no des consejos genéricos: basate en los datos del informe.

Contexto mínimo (el informe completo está en el archivo adjunto/pegado
`ganbaride-gemini-context.md`):

- Los diálogos están en registros inline `00 60 FE FE <texto Shift-JIS> 00` dentro de miembros
  `adt_*.bin`; el texto debe llenar exactamente el presupuesto del registro (si hay un `00` interno,
  el parser desalinea la siguiente instrucción y rompe escenas).
- Hay 4,811 páginas; 4,605 exceden el presupuesto actual (inglés promedio 54.26 caracteres vs
  capacidad full-width 27.16). El renderer muestra ~2 líneas por pantalla y cada línea tiene un
  límite visual de ~15 celdas/glyph (~30 bytes full-width); el exceso se corta, no hace wrap.
- `adv_font.tex` es un atlas 4bpp 512×256 de celdas 16×16; `adv_font.bin` es una tabla de 512
  códigos Shift-JIS de 2 bytes. Cada celda usa nibbles de sombreado (`0` fondo, `1` contorno,
  `12/13` antialias, `15` relleno).
- Se confirmó en dispositivo que el renderer acepta **códigos ASCII de 1 byte** si la entrada de
  tabla es little-endian `[ascii, 0x00]` (p. ej. `'C'` → `43 00` renderiza C; `00 41` da cuadrado).
- Se reemplazaron slots de kanji por minúsculas `ａ`–`ｚ`, espacio `U+3000` y 8 signos de
  puntuación. Quedan glifos japoneses que aún se usan en strings de UI sin traducir (p. ej.
  `ナレーション`), así que no se deben sobrescribir alegremente kana/kanji restantes.
- El stream ADT es bytecode con opcodes `[u16][FE FE]`; hay 90 opcodes y 107 contextos
  `(opcode, offset_operando)` con candidatos a punteros absolutos (`0x621f`, `0x6222`, `0x622a`,
  `0x6243`, `0x0003`, `0x0004`, `0x6400`, etc.) y constantes señuelo (`0x2000`, `0x4118`,
  `0x101c`, `0x30000`, `0x10024`) que coinciden con offsets de opcodes y no deben relocarse.
- Se implementó `append_member` para crecer miembros ADD y parcheo crudo de ROM por FAT/append
  (no usar `ndspy.saveToFile`, que reescribe el filesystem y rompe escenas). Se probó expandir
  `adt_pg.bin` +20/+40 bytes y la escena continúa cuando el relleno es correcto.
- Estado actual: ROM con 263 parches, 89 tests, 0 overflows; el último ajuste de minúsculas usa
  Pillow 15px sin `stroke_width` + contorno exterior (pendiente de confirmación visual final).

Quiero que respondas específicamente:

1. **Estrategia de capacidad:** ¿recomendás combinar códigos ASCII de 1 byte + ligaduras de 2
   letras por celda 16×16, hacer un repacker ADT completo, o un híbrido? Justificá con los límites
   de bytes por registro y de ~15 celdas visuales por línea. Explicá cómo distribuir el texto de
   una página (que puede tener varios registros y mostrarse de a 2 líneas) y cómo evitar cortes.
2. **Relocación ADT confiable:** proponé un método concreto para catalogar operandos/punteros por
   opcode y construir/verificar una tabla de relocación (parser/disassembler estricto, validación
   de targets, estrategia incremental, tests). ¿Cómo manejar `0x6243` (mezcla punteros/constantes
   según id), `0x622a` (tabla variable) y `0x621f` (tabla con count)? ¿Conviene relocalizar
   bloques/páginas completas en vez de offsets individuales?
3. **Minúsculas legibles:** ¿cómo generar los 26 glifos `ａ`–`ｚ` en 16×16 con sombreado `0/1/15`
   para que sean claros y coherentes con las mayúsculas originales, sin cerrar huecos (`i`, `s`,
   `a`, `m`)? ¿Bitmaps manuales, fuente pixel-art, derivación de mayúsculas? Si podés, danos una
   tabla/estrategia concreta.
4. **Paginación/wrap:** cómo reformatear `mt_cache.json` y/o añadir registros/líneas/páginas ADT
   respetando el límite visual; cómo validar que no falte texto y cómo medirlo con tests
   automáticos + emulador/dispositivo.
5. **Revisión crítica:** señalá cualquier error conceptual o simplificación riesgosa del informe y
   cualquier alternativa más simple que no hayamos considerado.

Entregable esperado: un plan por fases con decisiones recomendadas, pseudocódigo de las piezas
clave y una lista de riesgos/validaciones antes de tocar la ROM masivamente.
