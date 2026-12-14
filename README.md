# Kamen Rider Battle: Ganbaride — English translation

Patcher de Python que convierte la ROM japonesa de **Kamen Rider Battle: Ganbaride Card Battle
Taisen (NDS)** al inglés. La ROM original la aporta el usuario: este repositorio solo contiene
código, tests, documentación y datos de traducción.

## Uso

```bash
python translate.py "5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds"
```

- Genera `...en.nds` junto a la ROM de entrada.
- `--out ruta/rom.nds` para elegir la salida.
- `--strict` para fallar si falta alguna traducción o no entra en el presupuesto de bytes.

Requisitos: **Python 3.10+** (solo biblioteca estándar).

La ROM debe coincidir con el SHA-1 soportado:
`029acbe552a0354d7f7ee5778524f444813d6766` (código `B8RJ`). Otra versión se rechaza sin escribir.

## Estado

- **Texto: 100%** — 13.652 strings únicos / 50.420 copias (cartas, nombres, líneas fijas y los
  24 scripts de historia `adt_*`). Verificado re-extrayendo la ROM final: **0 registros japoneses**.
- **Traducción**: borrador asistido por máquina con glosario y ajuste al presupuesto de bytes. Se
  recomienda una pasada editorial para tono y fragmentos.
- **Menús/UI**: son gráficos (`tex\0`); el catálogo y el decoder están en `docs/tex-format.md` y
  `docs/ui-catalog.md`, pero la traducción visual de menús queda pendiente.
- **Tamaño de salida**: 134.217.728 bytes (128 MB). El parcheador reubica los `.paz` que crecen,
  actualiza la FAT, el tamaño de capacidad del header (`0x14`), el tamaño usado (`0x80`) y el CRC
  del header. No modifica la ROM original.

## Datos

- `data/ganbaride/patches.json`: tabla de parches (archivo, miembro, offset, presupuesto).
- `data/ganbaride/translations.jsonl`: traducciones bundleadas por `tm_key`.
- `data/ganbaride/translations-full.jsonl` y `manifest.json`: artefactos de desarrollo.

## Desarrollo

```bash
python -m pip install -r requirements.txt
python -m pytest tests/
python -m tools.nds_translate ganbaride-extract "<rom>.nds" --out out/ganbaride-full
python -m tools.nds_translate ganbaride-coverage --manifest out/ganbaride-full/manifest.json \
  --translations data/ganbaride/translations-full.jsonl
python -m tools.nds_translate ganbaride-bundle --manifest out/ganbaride-full/manifest.json \
  --translations data/ganbaride/translations-full.jsonl --out-dir data/ganbaride
```

## Legal

Las ROMs y los assets originales no se versionan ni se distribuyen. Este repositorio distribuye
solo herramientas y datos de traducción. Requiere que el usuario posea la ROM original.
