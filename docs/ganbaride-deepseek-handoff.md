# Plan arquitectónico y handoff para DeepSeek — Ganbaride NDS (ADT + `adv_font`)

> Documento autocontenido para pasarle directamente a DeepSeek (como archivo adjunto o contexto en el repo). Contiene el **prompt ejecutable** y la **especificación técnica completa** contrastada empíricamente contra los binarios reales (`adt_*.bin`, `adv_font.bin`, `adv_font.tex`, `mt_cache.json`).

---

## Prompt para DeepSeek

```text
Actuá como ingeniero senior de ROM hacking de Nintendo DS trabajando en el repositorio
`C:\repos\gambaride translation` (proyecto de traducción al inglés de
*Kamen Rider Battle: Ganbaride Card Battle Taisen*).

Leé primero el documento completo que acompaña este prompt (`docs/ganbaride-deepseek-handoff.md`)
y revisá las reglas del repositorio en `PRODUCT.md` y `AGENTS.md`.

Tu objetivo es ejecutar el plan técnico por fases descripto abajo, respetando estrictamente
estos principios:
1. **No asumir nada sin verificarlo contra los binarios reales** (`adt_*.bin`, `adv_font.bin`,
   `adv_font.tex`, `arm9.bin` y `out/ganbaride-full/mt_cache.json`).
2. **Corregir primero los bugs confirmados** en `tools/nds_translate/adt.py` (`text_payload_mask`
   off-by-one y el filtro `length % 2` que rompería ASCII 1-byte) y los errores conceptuales de
   `docs/ganbaride-gemini-context.md` (`0x0003`/`0x0004` son PC-relativos, `0x622a` es
   auto-relativo, faltaban `0x0009`/`0x000d`/`0x000f` y `0x620f`→`0x6210`).
3. **Priorizar el enfoque de menor riesgo:** validar primero el spike de ancho de avance de
   ASCII 1-byte + el comportamiento de `0x6001(1, 0)` y la estrategia de **trampolín `0x0003`**
   (cero relocación global) sobre `adt_pg.bin` y `adt_00.bin` antes de tocar los 25 miembros
   `adt_*.bin` en masa.
4. **No usar nunca `ndspy.saveToFile`** para reconstruir la ROM final: conservar el parcheo crudo
   por FAT/append + `append_member` en `paz/add.py` + recompresión LZS con roundtrip verificado.
5. **Validación estricta en cada fase:** ejecutar `python -m pytest tests/`, mantener 0 overflows,
   0 caracteres no mapeados, 0 colisiones con glifos usados por UI japonesa (`ナレーション`, etc.),
   y exigir confirmación de hardware/melonDS antes de avanzar a parcheo masivo.

Empezá proponiendo el plan concreto de cambios de la **Fase 0** (archivos exactos a tocar,
tests unitarios a agregar y ROM de spike a generar) y esperá confirmación antes de aplicar
cambios masivos sobre los 25 `adt_*.bin`.
```

---

## 1. Estrategia de capacidad

### Datos empíricos medidos sobre la ROM actual
- En `out/ganbaride-full/mt_cache.json` (12,847 entradas) la distribución de largos en inglés es **altamente asimétrica**:
  - `p50 = 22`, `p75 = 33`, `p90 = 61`, `p95 = 97`, `p99 = 179`, `max = 460` caracteres (promedio por página agrupada: **54.26**).
- En `adv_font.bin` (512 entradas totales) actualmente quedan **258 slots de kanji** (80 hiragana, 83 katakana, 79 full-width latín/puntuación, 12 otros símbolos, 258 kanji). **No** existen 400–460 slots libres sin romper textos de UI japoneses sin traducir (`ナレーション`, etc.).
- El límite visual medido en hardware es **~15 celdas de 16×16 por línea** (~240 px útiles en pantalla DS de 256 px) y **2 líneas por avance** (~30 celdas visibles por pantalla).

### Evaluación de alternativas

| Estrategia | Capacidad por línea | Capacidad por pantalla (2 líneas) | Cobertura real | Veredicto |
| :--- | :--- | :--- | :--- | :--- |
| **Solo ASCII 1-byte (si avanza 16 px)** | ~15 chars (15 B) | ~30 chars (30 B) | Sigue cortando ~75%+ de páginas por **límite visual**, aunque sobren bytes | **Insuficiente solo.** Útil para reducir a la mitad el tamaño en bytes de payloads/PAZ. |
| **ASCII 1-byte + avance 8 px / VWF** | ~28–30 chars | ~56–60 chars | Cubre ~75–85% en 1 pantalla; el 15–25% largo (`p90=61`, `p99=179`) igual requiere paginación | **Excelente multiplicador** si se confirma/parchea avance en `adv_font.bin`/ARM9. |
| **Ligaduras 2 letras / celda 16×16** | ~24–28 chars efectivos | ~48–56 chars | Con ≤200 slots kanji seguros (descontando UI), ratio ~1.6–1.7×; ~40%+ de páginas aún desbordan; 2 letras con contorno en 16×16 quedan ilegibles | **Descartar.** Alto costo visual y de mantenimiento; no resuelve la cola larga (`p95=97`, `max=460`). |
| **Expansión ADT (nuevas líneas y subpáginas `0x6001`)** | 15 chars (o 28–30 con half-width) | 30 chars × *N* subpáginas | **100% de las 4,811 páginas** sin descartar palabras | **Obligatorio** para cobertura total. |

### Decisión recomendada: **Híbrido (Expansión ADT con subpáginas `0x6001` + ASCII 1-byte)**

1. **Verificación inicial obligatoria sobre `adv_font.bin`:**
   El header de `adv_font.bin` (`0x00..0x3F`) tiene esta estructura exacta:
   ```text
   0x00: 16 (cell_w)   0x04: 16 (cell_h)   0x08: 32 (cols)     0x0C: 16 (rows)
   0x10:  8 (??)       0x14:  8 (??)       0x18: 64 (0x40)     0x1C:  2 (bytes/entry)
   0x20..0x3F: 16 × u16 offsets de fila (0x0040, 0x0084, 0x00C8, ..., 0x043C; paso = 68 B = 32×2 + 4 B pad)
   ```
   El Spike 1 (`tools/nds_translate/spikes.py`) solo probó `ABCD` copiando glifos de 16×16 y **no midió si los códigos ASCII 1-byte avanzan 8 px o 16 px** (ni qué controlan los dos `0x08` en `0x10..0x17`).
   - Probar en dispositivo una línea de 30 bytes ASCII (`CCCCCCCCCCCCCCCCCCCCCCCCCCCCCC`) y revisar la rutina de renderizado en `arm9.bin`:
     - Si el renderer **avanza 8 px** (o puede parchearse a 8–10 px / VWF), cada línea admite **~28–30 caracteres** (~56–60 por pantalla), reduciendo drásticamente los avances extra de página.
     - Si avanza **16 px fijo**, usar igual **ASCII 1-byte** (~95 slots en entradas `[ascii, 0x00]` usando solo slots kanji sin uso verificado) para **reducir a la mitad el crecimiento de `adt_*.bin` y mantener la ROM dentro de 128 MB**, mientras la expansión ADT resuelve el límite visual por paginación.

2. **Semántica real de los opcodes de diálogo (`0x60xx`) medida en los 25 `adt_*.bin`:**
   - `0x6001(2, speaker_or_box)`: **4,884** ocurrencias → **abrir caja / inicio de página**.
   - `0x6001(4, 0)`: **4,884** ocurrencias → **cerrar caja / fin de página** (simetría exacta 1:1 con `arg0=2`).
   - `0x6001(0, 0)`: **13,509** ocurrencias → **salto de línea (`\n`)**.
   - `0x6001(1, 0)`: **3,254** ocurrencias → **pausa / espera de botón A y avance de pantalla** dentro de la misma caja.
   - `0x6000 <texto>\0`: imprime texto en la posición actual del cursor (**dos `0x6000` seguidos sin `0x6001(0, 0)` se concatenan en la misma línea**, p. ej. `adt_pg.bin@0x04d8` + `0x0508`, o cuando `0x6002` cambia el color en medio de una oración como en `adt_pg.bin@0x0460..0x04b8`).

   Cada página `[0x6001(2, X) ... 0x6001(4, 0)]` se repagina en bloques de **máximo 2 líneas** de **máximo `W` celdas** (`W = 15` en 16 px; `W = 28` si se logra half-width 8 px), separando líneas con `0x6001(0, 0)` y pantallas con `0x6001(1, 0)` (confirmar en spike si `0x6001(1, 0)` limpia las 2 líneas o hace scroll de 1 línea; si hace scroll de 1 línea, cerrar/reabrir con `0x6001(4, 0)` + `0x6001(2, X)`).

---

## 2. Relocación ADT confiable (y alternativa de trampolín `0x0003`)

### Catálogo empírico real del bytecode ADT (25 archivos, 90 opcodes)
Al inspeccionar los 25 `adt_*.bin` corrigiendo el bug de máscara de `tools/nds_translate/adt.py`:
- **81 de 90 opcodes tienen longitud fija.** Solo **9** son de longitud variable: `0x6000` (texto), `0x621f` (tabla con count), `0x622a` (tabla variable), `0x620f`/`0x6210` (menús de opciones), `0x6238` (strings `.paz`), `0x000f` (switch), más `0x0003`/`0x0000` únicamente cuando hay datos inalcanzables detrás.
- **Semántica exacta de todos los punteros identificados (100% verificada en los 25 miembros):**
  1. **`0x0003` (5,151/5,151 = 100%) y `0x0004` (281/281 = 100%)**: saltos **PC-RELATIVOS** (`target = op_addr + 4 + int32(arg0)`), con 2,222 y 156 valores negativos. **NO son punteros absolutos.**
  2. **`0x622a` (250/250 = 100%)**: tabla de offsets **AUTO-RELATIVOS** (`target = entry_addr + int32(entry)`). Los valores negativos (`0xFFFFFF80` en `adt_00@0x80`, `0xFFFFFFD4` en `adt_02@0x2C`) cumplen `entry_addr + val == 0` (**sentinel de entrada vacía/NULL**).
  3. **`0x621f` (90/90 = 100%)**: punteros **ABSOLUTOS** (`mode: u32, count: u32, ptrs[count]: u32`).
  4. **`0x6222` (90/90 = 100%)**: dos punteros **ABSOLUTOS** en `+12` y `+16`.
  5. **`0x6243`**: `id: u32, val: u32, pad: u32`. **Exactamente `id ∈ {7, 8, 9}`** son punteros absolutos (simetría exacta: 365 / 365 / 365). El resto de `id` son constantes/flags y no deben relocarse.
  6. **Opcodes críticos que faltaban en el informe previo:**
     - `0x0009` (`+8`): salto condicional **auto-relativo** (`(op_addr + 8) + int32(arg1)`), típicamente `+0x0C` para saltear un `0x0003`.
     - `0x000d` (`+20`): `if (var == imm)` (`0x3d3d` = `"=="` en ASCII) con salto **auto-relativo** en `+20`.
     - `0x000f`: `switch (var)` con `count` en `+12` y tabla de saltos **auto-relativos** (`entry_addr + int32(entry)`).
     - `0x620f` → `0x6210`: `0x620f` contiene punteros **ABSOLUTOS hacia DATOS (no opcodes)** dentro del bloque `0x6210`; cada entrada de opción en `0x6210` es `[u32 choice_id][i32 rel_branch][char[] sjis_label\0]` (alineado a 4).
     - `0x6400` (`+8`): dio `32/37` hits con `op+4+b` y `17/37` con `abs` → **no adivinar**; verificar su handler en `arm9.bin` si se usa repacker completo.

### Opción A (RECOMENDADA): **Relocación por bloques con trampolín `0x0003` (cero relocación global)**

Como `0x0003` mide **8 bytes exactos** (`03 00 FE FE <i32 delta>`) y salta relativamente (`op_addr + 4 + delta`), cualquier bloque contiguo de diálogo `[start, end)` de tamaño `>= 8` bytes (en la práctica 36–200 bytes) sin saltos entrantes hacia su interior se parchea **in-place sin mover un solo byte del resto del archivo**:

```text
ANTES (tamaño original N >= 8 bytes, en offset B):
  B:       01 60 FE FE  02 00 00 00  <spk>   # open box
  B+12:    00 60 FE FE  <texto corto> 00 ..
  ...
  B+N-12:  01 60 FE FE  04 00 00 00  00..    # close box
  B+N:     <siguiente instrucción>

DESPUÉS (ningún offset < len(original) se desplaza -> 0 punteros rotos):
  B:       03 00 FE FE  <int32(P - (B + 4))> # salto al pool al final del miembro
  B+8:     <N - 8 bytes muertos (relleno 00)>
  B+N:     <siguiente instrucción (MISMO OFFSET QUE ANTES)>
  ...
  P (al final de adt_*.bin, alineado a 4):
           01 60 FE FE  02 00 00 00  <spk>
           00 60 FE FE  <línea 1> 00 [pad4]
           01 60 FE FE  00 00 00 00  00..    # newline
           00 60 FE FE  <línea 2> 00 [pad4]
           01 60 FE FE  01 00 00 00  00..    # wait [A]
           00 60 FE FE  <línea 3> 00 [pad4]
           01 60 FE FE  04 00 00 00  00..    # close box
           03 00 FE FE  <int32((B + N) - (end_op + 4))> # retorno exacto a B+N
```

- **Ventaja clave:** no toca `0x621f`, `0x6222`, `0x622a`, `0x6243`, `0x620f`/`0x6210`, `0x0003`/`0x0004`/`0x0009`/`0x000d`/`0x000f`, `0x6400` ni ningún opcode no catalogado.
- **Única restricción a validar en hardware:** que el buffer de RAM del juego para `adt_00.bin` (~430 KB original) admita el tamaño crecido con el pool al final (+~60–90 KB con ASCII 1-byte, o +~120–200 KB en full-width).

### Opción B (Fallback si RAM no alcanza o si hay que expandir opciones `0x6210`): **Desensamblador IR simbólico + verificación en `arm9.bin`**
1. Extraer la tabla de dispatch de opcodes `FE FE` desde `arm9.bin` / overlays (1–2 h en Ghidra/radare2) para obtener la verdad absoluta de los 90 opcodes.
2. Parsear `0 → len(data)` en modo estricto (fallar ante cualquier byte sobrante o opcode no catalogado).
3. Convertir todas las referencias (`ABS_CODE`, `ABS_DATA`, `PC_REL_4`, `SELF_REL`) en `LabelId` simbólicos, reemplazar nodos de diálogo, recalcular offsets y re-emitir todas las referencias desde el nuevo mapa `label → new_offset`.

#### Pseudocódigo de la Opción A (Trampolín `0x0003` con guardas estrictas)

```python
from enum import Enum, auto
import struct

class RefKind(Enum):
    ABS_CODE = auto()   # 0x621f[], 0x6222(+12,+16), 0x6243(id in {7,8,9})
    ABS_DATA = auto()   # 0x620f -> entradas dentro de 0x6210
    PC_REL_4 = auto()   # 0x0003(+4), 0x0004(+4): target = op_addr + 4 + i32
    SELF_REL = auto()   # 0x0009(+8), 0x000d(+20), 0x000f[], 0x622a[] (0 = null), 0x6210(+4)

def encode_text_insn(payload_bytes: bytes) -> bytes:
    """Genera [00 60 FE FE][payload][00][pad a 4B] sin NUL internos."""
    assert b"\x00" not in payload_bytes
    raw = b"\x00\x60\xfe\xfe" + payload_bytes + b"\x00"
    pad = (-len(raw)) & 3
    return raw + (b"\x00" * pad)

def emit_jump_0003(src_op_offset: int, target_offset: int) -> bytes:
    delta = target_offset - (src_op_offset + 4)
    return struct.pack("<HHi", 0x0003, 0xFEFE, delta)

def patch_adt_with_trampolines(
    data: bytes,
    page_replacements: dict[tuple[int, int], bytes],
) -> bytes:
    """
    page_replacements: {(block_start, block_end): new_dialogue_bytecode}
    Garantía: ningún offset < len(data) se desplaza.
    """
    ops = parse_strict_instructions(data)          # falla si quedan bytes sin parsear
    incoming_targets = collect_all_targets(ops)    # unión de ABS_CODE, PC_REL_4, SELF_REL

    out = bytearray(data)
    if len(out) % 4:
        out.extend(b"\x00" * (4 - (len(out) % 4)))

    for (start, end), new_code in sorted(page_replacements.items()):
        assert end - start >= 8, f"Bloque muy chico en {start:#x}"
        interior = [t for t in incoming_targets if start < t < end]
        if interior:
            raise ValueError(f"Salto interior {interior} dentro de [{start:#x}, {end:#x})")

        pool_addr = len(out)
        # 1) Parchear in-place con salto relativo al pool + relleno inalcanzable
        out[start : start + 8] = emit_jump_0003(start, pool_addr)
        out[start + 8 : end] = b"\x00" * (end - start - 8)

        # 2) Escribir bloque expandido en el pool + salto de retorno a `end`
        out.extend(new_code)
        ret_op_addr = len(out)
        out.extend(emit_jump_0003(ret_op_addr, end))

    return bytes(out)
```

---

## 3. Minúsculas legibles en `adv_font.tex` (16×16, sombreado `0/1/15`)

### Defectos exactos medidos en `adv_font.tex` actual
Al comparar píxel a píxel las mayúsculas originales (`Ａ`, `Ｅ`, `Ｉ`, `Ｍ`, `Ｓ`) con las minúsculas generadas por `tools/nds_translate/fontpatch.py`:
1. **Línea base desplazada 3 px hacia arriba:** las mayúsculas originales tienen relleno (`15`) en **`y = 3..13`** (altura 11 px, línea base `y = 13`, contorno inferior `y = 14`, fila `15` libre). `fontpatch.py` renderiza con `anchor="ls"` en `y = 11` (relleno `y = 3..10`), haciendo que las minúsculas floten 3 px por encima de las mayúsculas.
2. **Proporciones incompatibles:** las originales usan **astas verticales de 2 px (`@@`) y barras horizontales de 1 px (`@`)**. Pillow 15 px genera trazos de 1 px irregulares y recorta el punto de `ｉ` en `y = 0` sin borde superior.
3. **Contorno 8-conectado (`_outline_fill`) cierra huecos:** la vecindad de 8 inunda counters pequeños en `a`, `s`, `e`, `m` y funde el punto de `i` con su asta (`y = 2` queda `###`).

### Estrategia recomendada: **26 bitmaps pixel-art curados a mano + contorno 4-conectado con esquinas exteriores**
Guardar las 26 máscaras ASCII 16×16 en un módulo dedicado (p. ej. `tools/nds_translate/lowercase_glyphs.py`, sin dependencia de Pillow en runtime) siguiendo exactamente las métricas de las mayúsculas originales:

| Métrica | Filas `y` (relleno `15`) | Filas de contorno (`1`) | Regla de diseño |
| :--- | :--- | :--- | :--- |
| **Mayúsculas originales** | `3..13` (11 px) | `2..14` | Vertical 2 px (`@@`), horizontal 1 px (`@`) |
| **x-height minúsculas** (`a,c,e,m,n,o,r,s,u,v,w,x,z`) | **`6..13`** (8 px) | `5..14` | Misma línea base `y = 13`; hueco interior mínimo de **2–3 px** en `a, e, o, s` |
| **Ascendentes** (`b,d,f,h,k,l,t`) | **`3..13`** (11 px) | `2..14` | Igual altura que mayúsculas; panza en `6..13` |
| **Punto de `i` y `j`** | Punto en **`3..4`**, asta en **`7..13`** (`j` hasta `14`) | Contorno en `2`, filas `5..6` separan punto y asta | 2 filas entre punto (`y=4`) y asta (`y=7`) evitan confundir `i` con `I` |
| **Descendentes** (`g,j,p,q,y`) | Cuerpo `6..12`, cola hasta **`14`** | Borde inferior en **`15`** | Entra exacto en la celda 16×16 |
| **Ancho de relleno** | **7–10 px** (`i,l`: 2–4 px; `m,w`: 11–12 px) | +1 px por lado (`9–14 px`) | Centrado en `0..15` (o `1..7` si pasan a half-width 8 px) |

### Algoritmo de contorno sin cierre de huecos

```python
def shade_clean(mask: list[list[bool]]) -> list[list[int]]:
    h, w = 16, 16
    out = [[15 if mask[y][x] else 0 for x in range(w)] for y in range(h)]
    def on(x: int, y: int) -> bool:
        return 0 <= x < w and 0 <= y < h and mask[y][x]

    for y in range(h):
        for x in range(w):
            if mask[y][x]:
                continue
            ortho = on(x - 1, y) or on(x + 1, y) or on(x, y - 1) or on(x, y + 1)
            if ortho:
                out[y][x] = 1
                continue
            diag = on(x - 1, y - 1) or on(x + 1, y - 1) or on(x - 1, y + 1) or on(x + 1, y + 1)
            if diag:
                empty_ortho = sum(
                    not on(x + dx, y + dy) for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                )
                if empty_ortho == 4:
                    out[y][x] = 1
    return out
```

### Plantillas 16×16 de referencia (`.=0`, `@=15`, línea base `y=13`)

```text
      'a' (x=4..11)      'i' (x=6..9)       'm' (x=2..13)      's' (x=4..11)      'g' (x=4..11)
 0: ................   ................   ................   ................   ................
 1: ................   ................   ................   ................   ................
 2: ................   ................   ................   ................   ................
 3: ................   .......@@.......   ................   ................   ................
 4: ................   .......@@.......   ................   ................   ................
 5: ................   ................   ................   ................   ................
 6: .....@@@@@@.....   ................   ..@@.@@@..@@@...   .....@@@@@@.....   .....@@@@@@.....
 7: ....@@....@@....   ......@@@.......   ..@@@@@@@@@@@@..   ....@@....@@....   ....@@....@@....
 8: ..........@@....   .......@@.......   ..@@..@@..@@....   ....@@..........   ....@@....@@....
 9: .....@@@@@@@....   .......@@.......   ..@@..@@..@@....   .....@@@@@@.....   ....@@....@@....
10: ....@@....@@....   .......@@.......   ..@@..@@..@@....   ..........@@....   ....@@....@@....
11: ....@@....@@....   .......@@.......   ..@@..@@..@@....   ..........@@....   .....@@@@@@@....
12: ....@@...@@@....   .......@@.......   ..@@..@@..@@....   ....@@....@@....   ..........@@....
13: .....@@@@@.@@...   ......@@@@......   ..@@..@@..@@....   .....@@@@@@.....   ....@@....@@....
14: ................   ................   ................   ................   .....@@@@@@.....
15: ................   ................   ................   ................   ................
```

---

## 4. Paginación y wrap (`mt_cache.json` → bloques ADT)

### Pseudocódigo del paginador y compilador de bloques de diálogo

```python
MAX_CELLS_PER_LINE = 15   # 15 en 16px full-width; subir a 28 solo si se confirma avance 8px
MAX_LINES_PER_SCREEN = 2

def paginate_english(text: str, max_cells: int = MAX_CELLS_PER_LINE) -> list[list[str]]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        if len(w) > max_cells:
            if cur:
                lines.append(cur)
                cur = ""
            step = max_cells - 1
            while len(w) > max_cells:
                lines.append(w[:step] + "-")
                w = w[step:]
            cur = w
            continue
        cand = f"{cur} {w}".strip()
        if len(cand) <= max_cells:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if not lines:
        lines = [" "]
    return [lines[i : i + MAX_LINES_PER_SCREEN] for i in range(0, len(lines), MAX_LINES_PER_SCREEN)]

def compile_dialogue_block(speaker_arg: int, english: str, encode_fn) -> bytes:
    screens = paginate_english(english)
    out = bytearray()
    out.extend(struct.pack("<HHII", 0x6001, 0xFEFE, 2, speaker_arg))
    for s_idx, screen in enumerate(screens):
        if s_idx > 0:
            # Confirmar en Spike A si 0x6001(1,0) limpia caja de 2 líneas
            # o si requiere 0x6001(4,0) + 0x6001(2, speaker_arg)
            out.extend(struct.pack("<HHII", 0x6001, 0xFEFE, 1, 0))
        for l_idx, line in enumerate(screen):
            if l_idx > 0:
                out.extend(struct.pack("<HHII", 0x6001, 0xFEFE, 0, 0))
            out.extend(encode_text_insn(encode_fn(line)))
    out.extend(struct.pack("<HHII", 0x6001, 0xFEFE, 4, 0))
    return bytes(out)
```

### Reglas de preservación y validación automática
- **Bloques puros** (solo `0x6000`, `0x6001`, `0x6002` entre `0x6001(2, X)` y `0x6001(4, 0)`): se reemplazan completos por `compile_dialogue_block`.
- **Bloques mixtos** (con opcodes de animación/SFX `0x62xx`/`0x63xx` en medio): no cruzar el opcode intermedio; dividir en sub-bloques y paginar cada sub-bloque por separado.
- **Invariante 0 texto faltante (test sobre las 4,811 páginas):**
  - `normalize_ws(reconstructed_from_compiled_adt) == normalize_ws(expected_english)` (0 palabras descartadas).
  - `glyph_cells(line) <= MAX_CELLS_PER_LINE` y `len(screen) <= MAX_LINES_PER_SCREEN`.
  - 0 códigos ausentes en `adv_font.bin`.
  - Renderizado PNG automático de `AaBbCc...Zz` y 20 páginas largas sobre caja 240×32 px para inspección rápida.

---

## 5. Revisión crítica: errores y bugs activos a corregir primero

1. **`0x0003` y `0x0004` NO son punteros absolutos:** son 100% **PC-relativos** (`op_addr + 4 + i32`).
2. **`0x622a` NO es una tabla absoluta:** es 100% **auto-relativa** (`entry_addr + i32`, con `entry_addr + val == 0` como entrada nula).
3. **Opcodes de salto relativos omitidos:** `0x0009` (`+8`), `0x000d` (`+20`, `if ==`) y `0x000f` (`switch`) son auto-relativos y se romperían ante cualquier corrimiento de bytes.
4. **Punteros a datos (no a opcodes) omitidos:** `0x620f` apunta a entradas dentro de `0x6210` (menús de opciones), que a su vez tienen saltos relativos en `+4`.
5. **Bug off-by-one en `tools/nds_translate/adt.py` (`text_payload_mask`):** `range(record.file_offset, min(end + 1, len(data)))` enmascara el primer byte del siguiente opcode (`0x6001` en `adt_pg.bin@0x0478` y `0x04c0`). Debe ser `end = (record.file_offset + record.byte_len + 1 + 3) & ~3` y `range(record.file_offset, min(end, len(data)))`.
6. **Bug latente en `tools/nds_translate/adt.py` (`text_records`):** `if length < 2 or length % 2: continue` descartaría registros válidos con longitud impar de bytes ASCII 1-byte.
7. **Conteo optimista de slots libres en `adv_font.bin`:** solo quedan **258 kanji**, no 400–460; antes de reciclar slots, hacer censo exhaustivo de glifos usados fuera de `adt_*.bin`.
8. **Falta consultar `arm9.bin` / overlays:** revisar el dispatcher de `FE FE` y el renderer de `adv_font.bin` ahorra semanas de ingeniería inversa estadística.
9. **Alternativa más simple:** el **trampolín `0x0003`** al final de `adt_*.bin` evita relocar todo el bytecode si `adt_00.bin` cabe en RAM.

---

## Plan por fases

### Fase 0 — Corrección de `adt.py`, censo de glifos y 2 spikes (1–2 días)
1. Corregir `text_payload_mask` (off-by-one) y `text_records` (soportar largos impares / parseo por stream de opcodes) en `tools/nds_translate/adt.py`.
2. Implementar `parse_strict_instructions` y `collect_all_targets` cubriendo `ABS_CODE`, `ABS_DATA`, `PC_REL_4`, `SELF_REL` sobre los 25 `adt_*.bin` y validar 100% de cobertura sin bytes huérfanos.
3. Correr censo de glifos de `adv_font.bin` usados en strings no-ADT para definir la lista blanca exacta de slots kanji reciclables.
4. **Spike A (ROM de prueba en hardware/melonDS):**
   - Línea de 30 bytes ASCII 1-byte para medir si avanza 8 px o 16 px (y analizar `adv_font.bin[0x10..0x17]` / `arm9.bin`).
   - Primer bloque de `adt_pg.bin` expandido por **trampolín `0x0003`** con 3 pantallas separadas por `0x6001(1, 0)` para confirmar comportamiento de limpieza/scroll.

### Fase 1 — Fuente definitiva (1 día)
1. Reemplazar el generador Pillow de `tools/nds_translate/fontpatch.py` por los 26 bitmaps curados (línea base `y = 13`, `shade_clean`) + entradas ASCII 1-byte `[ascii, 0x00]` en slots libres verificados.
2. Generar preview PNG de alineación con `Ａ`–`Ｚ` originales y validar en hardware.

### Fase 2 — Trampolín `0x0003` en `adt_pg.bin` y `adt_00.bin` (2–3 días)
1. Aplicar `patch_adt_with_trampolines` + `compile_dialogue_block` a `adt_pg.bin` y `adt_00.bin` completo (~430 KB original).
2. Probar `adt_00.bin` en hardware real (límite de RAM + menús `0x620f`/`0x6210` + batallas).
   - Si cabe en RAM → continuar con trampolines para los 25 `adt_*.bin`.
   - Si desborda RAM → activar **Opción B** (verificar los 90 opcodes en `arm9.bin` y construir el reensamblador IR simbólico compacto).

### Fase 3 — Integración masiva y cierre (2 días)
1. Actualizar `tools/nds_translate/linefill.py` y `translate.py` para generar/aplicar los parches ADT + ADD (`append_member`) + parcheo crudo FAT/append.
2. Correr `python -m pytest tests/`, verificación `--strict` (0 missing, 0 overflows, 0 colisiones de UI, 0 texto perdido en las 4,811 páginas) y QA final en dispositivo/melonDS.

---

## Lista de riesgos y validaciones previas al parcheo masivo

| # | Riesgo | Validación obligatoria |
| :--- | :--- | :--- |
| 1 | Desborde de RAM al cargar `adt_00.bin` expandido | Probar `adt_00.bin` al tamaño final real en hardware (no solo emulador). |
| 2 | Salto entrante al interior de un bloque reemplazado por trampolín | Aserción estricta `interior == []` con `collect_all_targets` en los 25 archivos. |
| 3 | Semántica de `0x6001(1, 0)` (scroll 1 línea vs clear 2 líneas) | Confirmar visualmente en Spike A antes de generar las 4,811 páginas. |
| 4 | Colisión con glifos usados en UI japonesa (`ナレーション`, etc.) | Test automático de intersección vacía entre slots modificados y strings no-ADT. |
| 5 | ROM final supera 128 MB | Medir tamaño post-LZS; si excede, verificar `header[0x14]`, `header[0x80]` y CRC16 en `0x15E`. |
| 6 | NUL interno o desalineación a 4 bytes en `0x6000` | Test: 0 bytes `0x00` internos, instrucciones múltiplo de 4 B, roundtrip `parse_strict` y `LZS(ADD)` bit-a-bit. |
| 7 | Pérdida silenciosa de texto en wrap/paginación | Test sobre 4,811 páginas: `normalize(rebuilt) == normalize(mt_cache)` y `cells <= MAX_CELLS_PER_LINE`. |
| 8 | Regresión en escenas, menús y pestañas de UI | Recorrido manual en hardware/melonDS: prólogo completo, escena con `0x620f`/`0x6210`, página de ≥4 subpáginas y pestañas UI. |
