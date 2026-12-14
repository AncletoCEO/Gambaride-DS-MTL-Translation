# Formato `tex\0` y UI gráfica

Los menús, botones y títulos de Ganbaride son **imágenes**, no texto: no existe ninguna tabla de
strings de menú en los 1.490 `.paz` (6.528 miembros). Se editan como texturas.

## Header (40 bytes)

| Offset | Tipo | Significado |
|--------|------|-------------|
| `0x00` | 4 bytes | magic `tex\0` |
| `0x04` | u16/u16 | base / flags (2, 3 o 4) |
| `0x08` | u16 | formato: `5` = paleta al inicio, `6` = paleta al final, `256` = asset `.char` |
| `0x0A` | u16 | valor secundario (5, 3, 192, 256) |
| `0x0C` | u32 | tamaño del header (40) |
| `0x10` | u32 | ancho o tiles de 8 px |
| `0x14` | u32 | alto o tiles de 8 px (`1` = dimensión derivada del tamaño de píxeles) |
| `0x18` | u32 | fin del bloque de paleta |
| `0x1C` | u32 | tamaño del bloque de píxeles |
| `0x20` | u32 | reservado |
| `0x24` | u32 | reservado |

## Layout

- **Formato 5** (menús): header → paleta RGB555 → píxeles.
- **Formato 6** (atlas de fuente `adv_font.tex`): header → píxeles → paleta.
- Píxeles en **raster lineal** (no tiles 8x8), 4 o 8 bpp.
- El bpp se infiere de `pixel_size / (width * height)`; si `0x14 > 1`, `width/height` son tiles de
  8 px.

Verificado:

| Asset | Dimensiones | bpp | Layout |
|-------|-------------|-----|--------|
| `ycard.paz/menu_card.tex` | 256x256 | 4 | paleta al inicio |
| `fk_gm_m2d1.paz/button3D.tex` | 256x128 | 8 | paleta al inicio |
| `fk_gm_m2d1.paz/info_back.tex` | 512x128 | 8 | paleta al inicio |
| `adv_cmn0.paz/adv_font.tex` | 256x256 | 8 | paleta al final |

El API vive en `tools/nds_translate/tex.py`:

- `parse(data)` → `TextureImage` (dimensiones, bpp, paleta, píxeles, offsets).
- `replace_pixels(data, pixels)` → reescribe el bloque de píxeles con el mismo tamaño.
- `save_png(...)` / `indices_from_image(...)` → edición visual (requiere Pillow, solo desarrollo).

## Verificado y limitaciones

Decodifican correctamente (validado visualmente): `menu_card.tex` (256x256 4bpp),
`menu_card2.tex`, `button3D.tex`, `info_back.tex` y `adv_font.tex`.

Pendiente:

- Assets de ventana con paleta chica (`menu_cardwin.tex`, `mes_scanwin.tex`, `card_font.tex`):
  la geometría se infiere bien pero el índice de píxel excede la paleta declarada (falta el
  manejo de bancos de paleta o un segundo bloque de colores).
- `.char` (`fmt=256`): el parser lo rechaza explícitamente en lugar de escribir basura.
  Es un atlas con otro empaquetado (probablemente tiled) y hay que mapearlo aparte.
- `.scr`: tilemap de 32x32 entradas de 16 bits con header de 32 bytes (2.080 bytes por archivo).
  Falta mapear el formato de tiles y el asset `.char` asociado.

