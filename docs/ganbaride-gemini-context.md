# Contexto técnico: traducción de Ganbaride (NDS), fuente y expansión de diálogos ADT

Documento para consulta con Gemini. Resume el estado real del proyecto, los hallazgos medidos
contra la ROM y las limitaciones abiertas. No es documentación de usuario final.

## Proyecto y ROM

- Juego: `5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds`
  (NDS, 134,217,728 bytes).
- Workspace: `C:\repos\gambaride translation`.
- Pipeline standalone en Python stdlib (con `ndspy` solo para lectura/desarrollo):
  - `translate.py`: reconstruye la ROM aplicando `data/ganbaride/patches.json` (strings) y
    `data/ganbaride/texture-patches.json` (diffs de texturas) mediante parcheo crudo por FAT/append
    y recompresión LZS. **No** usa `ndspy.saveToFile` para la ROM final.
  - `tools/nds_translate/`: extractores, inyectores, editores de texturas (`menu_edit.py`),
    `font.py`, `fontpatch.py`, `linefill.py`, `textfmt.py`, `paz/add.py`, `paz/lzs.py`, `adt.py`,
    `spikes.py`.
- Cambio aspec activo: `aspec/changes/ganbaride-adt-expansion/` (proposal, tasks, specs).
- ROM actual: `out/ganbaride-full/ganbaride.en.nds`, SHA-1
  `cc698666a39f18f5f93403f3486de6c3d22ce80a`, 263 patches de textura (887,946 bytes diff),
  89 tests pasando, 0 missing/overflows/non-ASCII.
- Traducciones de página completas disponibles offline en
  `out/ganbaride-full/mt_cache.json` (4,811 páginas de `linefill.group_pages`).

## Problema principal: diálogos con personajes faltantes

Los registros de texto de `adt_*.bin` están inline en el stream de bytecode del VM:

```
... [instrucción] 00 60 FE FE <texto Shift-JIS> 00 00 [siguiente instrucción] ...
                  opcode 0x6000   payload          NUL/padding a 4 bytes
```

- El marcador es `60 FE FE` (parte de la palabra opcode `00 60 FE FE`).
- No hay prefijo de longitud; el texto termina en el primer `00`.
- El VM calcula la siguiente instrucción alineando a 4 bytes después del terminador. Si se escribe
  un `00` *dentro* del presupuesto de texto, el parser se desalinea y salta/corrompe escenas.
  El texto debe llenar exactamente el presupuesto del registro (con espacios full-width si hace
  falta) y dejar el terminador sólo al final.
- Medición sobre 4,811 páginas y 15,648 registros:
  - Promedio de la traducción inglesa por página: **54.26 caracteres**.
  - Capacidad actual en códigos full-width de 2 bytes: **27.16 caracteres** promedio.
  - **4,605 páginas** exceden el presupuesto; sólo **206** entran sin recortar.
- `linefill.py` agrupa registros por páginas usando `PAGE_OPCODE = 01 60 FE FE 04` y
  `MAX_GROUP_BYTES = 4000`, traduce la página completa y hace word-wrap en los presupuestos
  individuales de cada registro. Cuando no alcanza, descarta texto.

### Observaciones en hardware real

- La caja muestra unas **2 líneas** por pantalla/avance y los registros se van mostrando en grupos;
  hay que seguir confirmando la paginación exacta con el VM.
- Una línea visual admite como máximo ~**15 celdas/glyph full-width** (~30 bytes). Si se expande un
  registro a más de eso, el texto se **corta en el borde derecho** en vez de hacer wrap automático.
- Ejemplo: expandir +20 bytes mostró `This is a much` entero; +40 con más texto se cortó en ~15
  celdas.
- La pestaña naranja de diálogo sigue mostrando japonés (`ナレーション`, etc.), así que **no todos
  los glifos japoneses de `adv_font` están libres** si no se traducen también esos strings de UI.

## `adv_font` y estado de glifos

- `adv_font.bin`: tabla de 512 entradas (32 columnas × 16 filas), en bloques de 32 códigos Shift-JIS
  de 2 bytes con 4 bytes de relleno entre bloques.
- `adv_font.tex`: atlas **4bpp 512×256**, paleta al inicio (256 colores = 16 bancos de 16),
  píxeles en offset 552. Celdas de **16×16**.
- Cada píxel del glifo es un **nibble de sombra** (`0` fondo, `1` contorno oscuro, `12/13`
  antialias, `15` relleno brillante). El renderer elige el banco de color según el texto.
- El work previo reemplazó:
  - 26 slots de kanji por `ａ`–`ｚ` full-width.
  - 1 slot (`乙`) por espacio `U+3000`.
  - 8 slots de kanji por puntuación faltante: `’`, `：`, `；`, `％`, `＠`, `＃`, `＝`, `～`.
- Las minúsculas pasaron por varias iteraciones:
  - Pillow con `stroke_width=1`: `i`/`I`, `s`/`8`, `a`/`m` deformes.
  - Glifos de `fonts.NFTR` con contorno exterior: el contorno cierra huecos (`i`→`I`, `s`→`8`).
  - Estado actual: Pillow default bitmap **15 px sin `stroke_width`**, línea base 11, relleno `15`
    y contorno exterior `1`. Se ve mejor en preview local, pendiente de confirmación visual final en
    dispositivo.

## Spike de ASCII de 1 byte (resultado confirmado en dispositivo)

Se probaron 4 slots de kanji con entradas ASCII de 1 byte y un registro de diálogo `ABCD`:

- `A`/`B` con bytes de tabla `00 41` / `00 42` → se dibujaron como **cuadros vacíos**.
- `C`/`D` con bytes de tabla `43 00` / `44 00` → se dibujaron correctamente como **C** y **D**.

Conclusión: el renderer **acepta códigos ASCII de 1 byte** si la tabla de la fuente contiene una
entrada de 16 bits **little-endian `[ascii, 0x00]`** para ese código (p. ej. `'C'` = `43 00`).
Esto abre una vía para duplicar la capacidad de bytes sin repackear el bytecode, aunque el límite
visual de ~15 celdas por línea sigue aplicando.

## Spikes de expansión ADT (resultado confirmado)

- Se expandió el primer registro de `adt_pg.bin` en +20 y +40 bytes, creciendo el miembro ADD.
- `adt_pg.bin` no tiene punteros no-decoy apuntando a la cola desplazada; sus únicos punteros
  reales (`0x6243` ids 7–9 → `0x2b4`/`0x2ac`) apuntan antes del primer texto.
- Una vez corregido el relleno (sin NUL internos), la escena continúa y muestra el texto expandido.
- Para crecer miembros ADD se implementó `append_member` en `paz/add.py`: agrega el payload al
  final del ADD y actualiza offset/size en la entrada de 32 bytes. Para no superar los 128 MB, se
  coloca el PAZ recompresionado en el hueco libre después del mayor `end` de la FAT.
- **Importante:** usar `ndspy.saveToFile` para generar ROMs de prueba reescribe el filesystem y
  rompe escenas; hay que parchear los bytes crudos de la ROM y actualizar FAT/header si se cruza
  el límite de capacidad.

## Catálogo parcial del VM ADT

- 25 miembros `adt_*` (`adt_pg.bin` + `adt_00..23.bin`), 90 opcodes únicos con palabra
  `[opcode u16][FE FE]`.
- Contextos de punteros absolutos detectados (107 contextos `(opcode, offset_operando)`):
  - `0x621f`: cabecera `mode, count` + `count` punteros a inicios de instrucción.
  - `0x6222`: dos punteros inline en `+12` y `+16`.
  - `0x622a`: tabla variable de offsets entre el opcode y la siguiente instrucción.
  - `0x6243`: `id, value, 0`; ids `7–9` guardan punteros, otros ids constantes (`0x3000`,
    `0x106`, etc.).
  - `0x0003` (+4), `0x0004` (+4), `0x6400` (+8), `0x620f` (+20), etc.
- Constantes señuelo que **no** deben relocarse (coinciden con offsets de opcodes):
  - `0x2000` 743× en `0x6301/0x6303`
  - `0x4118` 652× en `0x6600/0x6608/0x650x`
  - `0x101c` 309× en `0x6302/0x6303`
  - `0x30000` 151× en `0x622e`
  - `0x10024` 151× en `0x6303`
- Un escaneo heurístico de “todo u32 que apunte a un opcode” corrompe constantes; el repacker
  necesita un esquema de operandos por opcode o una tabla de relocación explícita y fallar ante
  opcodes/punteros no clasificados.
- Hay opcodes con strings/estructuras inline (`0x6208`, `0x620a`, `0x620d`, `0x620e`, `0x622d/2e`,
  `0x6238`, `0x623b/3c/3d`, etc.) y tablas de datos; no todos los operandos son punteros.

## Archivos relevantes

- `tools/nds_translate/fontpatch.py`: parche de tabla/atlas de `adv_font` (espacio, minúsculas,
  puntuación extra).
- `tools/nds_translate/adt.py`: `text_records`, `opcode_words`, `pointer_candidates`,
  `KNOWN_DECOY_CONTEXTS`.
- `tools/nds_translate/spikes.py`: generador de `spike-ascii`, `spike-relocate-20/40`.
- `tools/nds_translate/linefill.py`: agrupación y wrap de páginas.
- `tools/nds_translate/textfmt.py` y `translate.py`: mapeo full-width y encoding.
- `tools/nds_translate/paz/add.py`: `append_member` y parseo ADD.
- `out/ganbaride-full/mt_cache.json`: traducciones completas por página.
- `aspec/changes/ganbaride-adt-expansion/proposal.md`, `tasks.md`,
  `specs/story-dialogue-capacity/spec.md`.

## Preguntas para Gemini

1. **Arquitectura de capacidad:** con el dato de que ASCII 1-byte funciona si la tabla guarda
   `[ascii, 0x00]`, ¿conviene combinar (a) códigos ASCII 1-byte para caracteres individuales,
   (b) slots de glyph con ligaduras de 2 letras en una celda 16×16, y/o (c) un repacker ADT?
   ¿Cómo repartir los ~48 bytes de presupuesto por línea y el límite visual de ~15 celdas para
   maximizar texto completo sin cortar en pantalla? ¿Cómo encaja la paginación de 2 líneas por
   pantalla?
2. **Relocación ADT segura:** ¿cuál es la mejor estrategia para descubrir/validar el esquema de
   operandos de los 90 opcodes (especialmente `0x6243`, `0x622a`, `0x621f`, `0x0003`, `0x0004`,
   `0x6400`) y construir una tabla de relocación verificable? ¿Conviene un parser/disassembler
   estricto, tablas por opcode, una validación por patrones, o relocalizar bloques completos en vez
   de offsets individuales? ¿Cómo probar sin romper el VM?
3. **Minúsculas:** ¿cuál es la mejor forma de generar 26 glifos minúsculas 16×16 que combinen con
   las mayúsculas originales y usen sólo sombreado `0/1/15` (sin cerrar huecos como `i`/`s`)?
   ¿Diseñar bitmaps 8×16/16×16 a mano, usar una fuente pixel-art existente, o derivar de
   mayúsculas? Se aprecian sugerencias concretas de algoritmo o set de bitmaps.
4. **Paginación y wrap:** dado que el renderer muestra ~2 líneas por pantalla y cada línea limita
   ~15 celdas, ¿cómo debería reorganizarse la traducción de página (`mt_cache.json`) y/o el formato
   de registros ADT para que no falten oraciones? ¿Añadir más registros/líneas, nuevas páginas,
   o usar ligaduras para reducir celdas?
5. **Riesgos/errores detectados:** ¿ves algún error conceptual en estas conclusiones o algún camino
   más simple que no estemos considerando? Por favor respondé con un plan concreto priorizado y
   pseudocódigo donde aplique, en español.
