# Proposal: Traducción completa al inglés de Kamen Rider Battle — Ganbaride (NDS)

## Problem

La traducción anterior (change `translate-kamen-rider-nds` en `C:\repos\nds`) se cerró como
"completa", pero al ejecutar la ROM generada los menús y buena parte del juego siguen en japonés.
La verificación hecha en esta sesión sobre `C:\repos\nds\out\ganbaride\ganbaride.en.nds` confirma
que la ROM sí contiene inglés, pero **solo en 3 miembros ADD**:

| Miembro | Strings únicos | Copias parcheadas |
|---------|----------------|-------------------|
| `CardComment.bin` | 3.710 | 34.488 |
| `RiderName.bin` | 79 | 212 |
| `adv_fixed.bin` | 29 | 72 |
| **Total** | **3.818** | **34.772** |

Lo que quedó fuera y explica el síntoma reportado:

1. **Historia**: los scripts `adt_*.bin` (24 miembros en `adt_*.paz`, incluido el prólogo
   `adt_pg.bin`) nunca se extrajeron. Un barrido de esta sesión detecta **≈15.800 ocurrencias** de
   texto SJIS real en esos miembros (solo `adt_00.bin` tiene ≈4.100). Todo el modo historia sigue
   en japonés.
2. **Menús y UI**: no son texto SJIS. El barrido de los **1.490 `.paz`** (6.528 miembros únicos)
   encuentra solo 33 miembros no gráficos con japonés: los 3 ya traducidos, los 24 `adt_*`, y
   tablas de fuente (`adv_font.bin`, `name_font.bin`). No existe ninguna tabla de etiquetas de
   menú. Los assets de menú son **gráficos**: texturas con magic `tex\0`
   (`menu_card.tex`, `menu_cardwin.tex`, `button3D.tex`, `info_back.tex`,
   `freeride_cardgetBG.tex`, `ver1_title.char`, `key.char`, `story_*.char`) y tilemaps
   `.scr`/`.char`. El título del juego también se renderiza desde textura (verificado en captura).
   El pipeline anterior solo toca `TEXT_MEMBERS = {adv_fixed.bin, RiderName.bin, CardComment.bin}`,
   así que los menús nunca podían cambiar.
3. **Validación inexistente de cobertura**: el "validator" del entregable fue `boot`; la ROM
   arranca en melonDS pero no se verificó ni una pantalla de menú ni el modo historia.
4. **Salida inconsistente**: la ROM entregada mide **66.359.976 bytes** (sin padding) mientras
   `delivery-summary.json` declara 67.108.864.
5. **Empaquetado**: el objetivo de producto es un release con un script que reciba la ROM del
   usuario y devuelva la ROM en inglés. Hoy el flujo son comandos sueltos sobre un repo que
   contiene ROMs; eso no es distribuible (copyright) ni usable por un tercero.

## Proposed change

Completar la traducción de Ganbaride y empaquetarla como herramienta de release:

```
ROM original del usuario (.nds)
   │  translate.py  (verifica SHA-1 de una ROM soportada)
   ▼
extracción (ADD/LZS) ──► datos de traducción bundleados (data/*.jsonl)
   │
   ├── texto SJIS: adv_fixed / RiderName / CardComment / adt_*
   └── UI gráfica: atlas tex\0 + tilemaps .scr/.char  ──► render inglés ──► re-encode
   ▼
ROM EN reconstruida (LZS + ADD, padding correcto) + reporte de cobertura
```

Líneas de trabajo:

- **Historia (`adt_*`)**: extender el extractor/inyector al formato real de estos scripts
  (registros terminados en `0x00` precedidos por el marcador `60 FE FE`), conservando códigos de
  control y el presupuesto de bytes; deduplicar por `tm_key`.
- **Menús/UI**: fase de descubrimiento para decodificar `tex\0` (header de 40 bytes, paleta RGB555
  y pixel data tiled) y `.scr`/`.char`, catalogar cada etiqueta visible y mapear asset → pantalla.
  Luego reemplazar las regiones de texto por inglés (misma dimensión de atlas, misma paleta) y
  reinsertar el asset en su ADD/LZS.
- **Traducción**: aprovechar la memoria de traducción existente (3.818 strings) y traducir la
  historia y la UI con glosario, contexto de escena y ajuste al presupuesto de bytes.
- **Entrega**: un CLI standalone `translate.py <rom.nds> [--out <archivo>]` con datos bundleados,
  sin dependencias externas en runtime (parser FAT/FNT propio), README de uso y zip de release.
- **QA**: reporte de cobertura por miembro y por pantalla, validación estructural (roundtrip
  LZS/ADD, diff acotado, no-op byte-idéntico) y checklist de emulador con capturas de menús y de
  historia.

## Scope

**In scope**

- Traducción al inglés ASCII de la historia completa (`adt_*`), de los menús/UI renderizados como
  gráficos y de todo texto pendiente de `adv_fixed`, `RiderName` y `CardComment`.
- Descubrimiento y documentación del formato `tex\0` y de los tilemaps `.scr`/`.char`.
- Inyección same-byte-length en ADD/LZS con padding y reconstrucción del Nitro FS.
- CLI standalone para el release, con verificación de ROM soportada y datos bundleados.
- Reportes de cobertura, tests con `pytest` y evidencia de emulador.
- Pull request/release en GitHub cuando el usuario cree el repositorio.

**Out of scope**

- Rider Generation 1 y 2 (comparten tooling, pero no son el objetivo de este change).
- Audio, voces, modelos 3D y animaciones.
- Traducción a idiomas distintos del inglés.
- Distribuir ROMs, assets con copyright o traducciones completas como ROM.
- Formato de parche (`xdelta`/IPS): se decide en un change posterior.

## Assumptions

- El usuario aporta la ROM; el repo no contiene ROMs ni assets extraídos.
- Inglés ASCII de medio ancho, mismo presupuesto de bytes por string.
- Solo se soporta la ROM con el SHA-1 verificado (`029acbe552a0354d7f7ee5778524f444813d6766`,
  código `B8RJ`); otra versión se rechaza con mensaje explícito.
- Las etiquetas de menú son redibujables en el mismo espacio de atlas; si una pantalla no lo
  permite, se documenta como limitación en lugar de romper el asset.

## Risks

| Riesgo | Mitigación |
|--------|------------|
| `adt_*` usa opcodes/control codes desconocidos y la inyección rompe el VM. | Fase 0 con volcado de registros y pruebas en una sola escena antes de traducir en masa; validación de re-extracción y playtest. |
| El 0x00 terminador se desplaza o el padding con espacios altera el render. | Presupuesto estricto por registro, mantener el `0x00` en su offset, diff byte a byte y test no-op. |
| Las etiquetas de menú no entran redibujadas en el espacio disponible. | Catálogo de regiones con tamaño máximo, fuentes condensadas y revisión visual; las que no entren se documentan. |
| El formato `tex\0` no se decodifica del todo (campos desconocidos del header). | Fase 0 con roundtrip: decode → re-encode byte-idéntico de un atlas antes de editar; si falla, se preserva el asset original. |
| Recomprimir LZS excede el tamaño del miembro y rompe offsets del ADD. | El pipeline previo valida roundtrip y reconstruye vía `ndspy`; se mantiene y se agrega verificación de tamaño por miembro. |
| La ROM de salida queda sin padding (bug detectado). | Normalizar al tamaño original/potencia de dos y verificar header y tamaño en QA. |
| Traducción de historia con overflows frecuentes. | Presupuesto por string, reporte de overflows, abreviaturas y edición manual de casos críticos. |
| El release depende de `ndspy` y complica la instalación. | CLI con parser FAT/FNT propio en stdlib; `ndspy` solo para desarrollo/tests. |
| Copyright. | El repo contiene solo código y datos de traducción; se distribuye el script, nunca ROMs ni assets. |

## Decisiones

- **memory_key:** `ganbaride/ui-text-source`
  **Elección:** tratar los menús/UI como gráficos (`tex\0` y tilemaps `.scr`/`.char`) y redibujarlos.
  **Descartado:** seguir buscando una tabla de strings de menú.
  **Justificación:** barrido de los 1.490 `.paz` (6.528 miembros): no hay etiquetas de menú en texto
  SJIS; los assets de menú y el título son texturas; la captura del título muestra el logo como
  imagen.
  **Refs:** `C:\repos\nds\docs\per-game-notes.md`; inventario de miembros de esta sesión.
  **Estado:** propuesto

- **memory_key:** `ganbaride/delivery-format`
  **Elección:** distribuir un CLI standalone + datos de traducción; el usuario aporta la ROM.
  **Descartado:** distribuir ROM parcheada o un repo con ROMs.
  **Justificación:** pedido explícito del usuario (release con `.py` que recibe la ROM) y copyright.
  **Refs:** `translate.py`; `README.md`; `PRODUCT.md`.
  **Estado:** aprobado

- **memory_key:** `ganbaride/injection-mode`
  **Elección:** parcheo same-byte-length dentro del miembro ADD, recompresión LZS y reconstrucción
  del FS.
  **Descartado:** expandir miembros o reubicar punteros/offsets.
  **Justificación:** el VM de scripts y el ADD referencian offsets fijos; el pipeline previo ya
  validó roundtrip y diff acotado.
  **Refs:** `tools/nds_translate/paz/ganbaride.py`.
  **Estado:** aprobado

- **memory_key:** `ganbaride/adt-record-format`
  **Elección:** extraer texto `adt_*` por marcador `60 FE FE` + terminador `0x00`.
  **Descartado:** asumir prefijo `u8` de longitud como en Rider Generation.
  **Justificación:** volcado hex de `adt_00.bin`: `... 60 fe fe <SJIS> 00 00` con opcodes entre
  registros; no hay prefijo de longitud.
  **Refs:** análisis de `adt_00.bin` de esta sesión.
  **Estado:** propuesto

- **memory_key:** `ganbaride/output-padding`
  **Elección:** normalizar el tamaño de la ROM de salida al original/potencia de dos.
  **Descartado:** guardar el tamaño que devuelve `ndspy` (66.359.976 bytes).
  **Justificación:** el entregable anterior quedó sin padding y en desacuerdo con su propio resumen
  de entrega; algunos emuladores/flashcarts esperan potencias de dos.
  **Refs:** `data/ganbaride/ganbaride.en.report.json`.
  **Estado:** aprobado

## Success criteria

- La ROM generada arranca y muestra en inglés: título/menús principales, modo historia (prólogo y
  al menos una escena completa), cartas y textos fijos.
- Reporte de cobertura: 100% de los strings extraídos traducidos o justificados como `skip`.
- Validación estructural en verde: roundtrip LZS/ADD, diff limitado al manifiesto, no-op
  byte-idéntico, tamaño/header correctos.
- Un tercero puede descargar el release, ejecutar `python translate.py <rom.nds>` y obtener la ROM
  en inglés sin pasos manuales.
- El repo no contiene ROMs ni assets con copyright.
