# Supported ROM

| Field | Value |
|-------|-------|
| Game | Kamen Rider Battle: Ganbaride Card Battle Taisen (Japan) |
| Reference file | `5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds` |
| Game code | `B8RJ` |
| Internal title | `GANBARIDE DS` |
| Size | 67,108,864 bytes (64 MiB) |
| SHA-1 | `029acbe552a0354d7f7ee5778524f444813d6766` |
| Filesystem | Nitro FS, 1,506 files (1,490 `.paz`) |

`translate.py` only accepts a ROM with this SHA-1. Any other version (bad dump, other region,
already patched ROM) is rejected with an explicit message and no output.

## Output

- Default name: `<name>.en.nds`, next to the input ROM.
- Size: the patcher grows the image when relocated archives need more space and updates the
  header capacity (`0x14`), used size (`0x80`) and header CRC.
- The original ROM is never modified in place.

## Legal

The ROM is supplied by the user and is not versioned. The repository and the release contain only
code, tests, documentation and translation data.
