# ROM soportada

| Campo | Valor |
|-------|-------|
| Juego | Kamen Rider Battle: Ganbaride Card Battle Taisen (Japan) |
| Archivo de referencia | `5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds` |
| Código de juego | `B8RJ` |
| Título interno | `GANBARIDE DS` |
| Tamaño | 67.108.864 bytes (64 MiB) |
| SHA-1 | `029acbe552a0354d7f7ee5778524f444813d6766` |
| Sistema de archivos | Nitro FS, 1.506 archivos (1.490 `.paz`) |

`translate.py` solo acepta una ROM con este SHA-1. Cualquier otra versión (bad dump,
otra región, ROM ya parcheada) se rechaza con un mensaje explícito y sin escribir salida.

## Salida

- Nombre por defecto: `<nombre>.en.nds`, junto a la ROM de entrada.
- Tamaño: se conserva el tamaño original (padding con `0x00` si la reconstrucción queda más
  corta).
- La ROM original nunca se modifica in-place.

## Legal

La ROM es aportada por el usuario y no se versiona. El repositorio y el release contienen solo
código, tests, documentación y datos de traducción.
