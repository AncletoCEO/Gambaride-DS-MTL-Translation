# `adt_*` script format (story mode)

The 24 `adt_*.bin` members (plus the `adt_pg.bin` prologue) live inside `adt_*.paz`
(`LZS\0` → `add\0`). Each dialogue line is a record:

```
60 FE FE  <Shift-JIS text>  00
marker    text               NUL
```

- The `60 FE FE` marker precedes the text (3 bytes).
- The text is Shift-JIS and ends with `0x00`.
- There is no length prefix: the length is `end - start`.
- Records are fragments of up to 30 bytes (15 Japanese characters), not full lines.
- No control bytes were found inside valid text: any chunk containing a byte `< 0x20` is rejected
  as a false positive (binary data or opcodes that happen to contain the marker).

## Font and encoding

The story renderer does **not** map ASCII. `adv_font.bin` (inside `adv_cmn0.paz` / `adv_cmn1.paz`)
lists the supported characters: hiragana, katakana, digits, full-width Latin `Ａ`–`Ｚ`, a few
lowercase letters (`ｏ`, `ｒ`) and a limited kanji set. ASCII text is rendered as squares because
those codes are not in the table.

- Supported Latin: full-width `ＡＢＣ…Ｚ`, full-width `０１２…９`, `＋−＆”！？．，（）／`.
- Not supported: half-width ASCII (`A`–`Z`, `a`–`z`, digits), lowercase full-width (`ａ`–`ｚ`).
- A space must be checked separately: the table has no `U+3000` entry, so verify how the renderer
  advances the cursor before relying on spaces.

## Evidence

- `adt_pg.bin` (prologue): 99 valid records; the text reads as continuous dialogue
  (`ここは西京シティ、` → `ショッピングセンター` → …).
- `adt_00.bin`: 4,292 valid records out of 13,100 marker hits; the rest is binary/opcodes.
- Full extraction: 15,648 `marker+nul` copies in 24 members, 9,834 unique strings.

## Injection

- Only the text range (`file_offset`, `byte_len`) is replaced.
- The marker and the `0x00` terminator stay intact.
- Shorter translations are padded with `0x20`; longer ones fail in strict mode.
- The injector verifies the marker before writing (`Marker mismatch`).

## Extraction

```powershell
python -m tools.nds_translate ganbaride-extract "<rom>.nds" --out out/ganbaride-full
python -m tools.nds_translate ganbaride-coverage `
  --manifest out/ganbaride-full/manifest.json `
  --translations data/ganbaride/translations-full.jsonl `
  --out out/ganbaride-full/coverage.json
```
