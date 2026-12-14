"""Shift-JIS text scanner.

Kamen Rider Rider Generation 1/2 store dialogue as a one-byte length prefix
followed by that many Shift-JIS bytes. The scanner validates the whole range,
rejects control bytes, and records enough metadata to patch it in place.
"""

from __future__ import annotations

from dataclasses import dataclass

# Shift-JIS lead byte ranges used by the retail games.
_LEAD_RANGES = ((0x81, 0x9F), (0xE0, 0xEF))
_TRAIL_RANGES = ((0x40, 0x7E), (0x80, 0xFC))

# ASCII symbols that appear in binary data far more often than in dialogue.
_SUSPICIOUS_ASCII = set("\\`{}~^|[]_")


@dataclass(frozen=True)
class StringHit:
    file_offset: int
    byte_len: int
    text: str
    char_count: int
    jp_count: int
    ascii_count: int
    prefix_offset: int = 0


def _in_ranges(value: int, ranges: tuple[tuple[int, int], ...]) -> bool:
    return any(low <= value <= high for low, high in ranges)


def is_japanese_char(ch: str) -> bool:
    cp = ord(ch)
    return (
        0x3040 <= cp <= 0x30FF  # hiragana + katakana
        or 0x3400 <= cp <= 0x4DBF  # CJK extension A
        or 0x4E00 <= cp <= 0x9FFF  # CJK unified ideographs
        or 0x3000 <= cp <= 0x303F  # CJK punctuation
        or 0xFF01 <= cp <= 0xFF60  # full-width forms
        or 0xFF61 <= cp <= 0xFF9F  # half-width katakana
        or 0xFFE0 <= cp <= 0xFFE6  # full-width signs
    )


def is_printable_char(ch: str) -> bool:
    cp = ord(ch)
    if 0x20 <= cp <= 0x7E:
        return True
    if 0x2000 <= cp <= 0x206F:  # general punctuation: ellipsis, dashes, quotes
        return True
    if 0xFE30 <= cp <= 0xFE4F:  # CJK compatibility forms
        return True
    return is_japanese_char(ch)


def is_halfwidth_katakana(ch: str) -> bool:
    return 0xFF61 <= ord(ch) <= 0xFF9F


def has_fullwidth_kana(text: str) -> bool:
    return any(
        0x3040 <= ord(ch) <= 0x30FF and not is_halfwidth_katakana(ch) for ch in text
    )


def is_plausible_text(
    text: str,
    *,
    jp_count: int,
    ascii_count: int,
    require_kana: bool = True,
    allow_halfwidth: bool = False,
) -> bool:
    """Discard binary data that merely decodes as Shift-JIS."""
    if len(text) > 4 and len(set(text)) < 3:
        return False
    if any(ch in _SUSPICIOUS_ASCII for ch in text):
        return False
    if not allow_halfwidth and any(is_halfwidth_katakana(ch) for ch in text):
        return False
    if ascii_count > jp_count:
        return False
    if require_kana and not has_fullwidth_kana(text):
        return False
    return True


def decode_unit(data: bytes | bytearray, offset: int, end: int) -> tuple[str, int] | None:
    """Decode one printable Shift-JIS unit. Returns (char, byte_size)."""
    if offset >= end:
        return None
    lead = data[offset]

    if 0x20 <= lead <= 0x7E:
        return chr(lead), 1

    # Half-width katakana are valid single-byte Shift-JIS characters.
    if 0xA1 <= lead <= 0xDF:
        try:
            ch = bytes(data[offset : offset + 1]).decode("shift_jis")
        except UnicodeDecodeError:
            return None
        return (ch, 1) if len(ch) == 1 else None

    if _in_ranges(lead, _LEAD_RANGES):
        if offset + 1 >= end:
            return None
        trail = data[offset + 1]
        if not _in_ranges(trail, _TRAIL_RANGES):
            return None
        try:
            ch = bytes(data[offset : offset + 2]).decode("shift_jis")
        except UnicodeDecodeError:
            return None
        if len(ch) != 1:
            return None
        return ch, 2

    return None


def scan_prefixed(
    data: bytes | bytearray,
    *,
    min_len: int = 4,
    max_len: int = 200,
    min_jp: int = 3,
    min_chars: int = 3,
    require_kana: bool = True,
    allow_halfwidth: bool = False,
) -> list[StringHit]:
    """Find ``u8 length + Shift-JIS text`` strings in a byte range.

    Control bytes, invalid Shift-JIS pairs and runs without enough Japanese
    characters are rejected. On a hit the scanner resumes after the string so
    nested false candidates are not reported.
    """
    hits: list[StringHit] = []
    size = len(data)
    offset = 0

    while offset < size - 1:
        length = data[offset]
        if not (min_len <= length <= max_len) or offset + 1 + length > size:
            offset += 1
            continue

        end = offset + 1 + length
        cursor = offset + 1
        chars: list[str] = []
        jp_count = 0
        ascii_count = 0
        valid = True

        while cursor < end:
            unit = decode_unit(data, cursor, end)
            if unit is None:
                valid = False
                break
            ch, unit_size = unit
            if not is_printable_char(ch):
                valid = False
                break
            chars.append(ch)
            if is_japanese_char(ch):
                jp_count += 1
            elif 0x20 <= ord(ch) <= 0x7E:
                ascii_count += 1
            cursor += unit_size

        if valid and cursor == end:
            text = "".join(chars)
            if (
                len(text) >= min_chars
                and jp_count >= min_jp
                and is_plausible_text(
                    text,
                    jp_count=jp_count,
                    ascii_count=ascii_count,
                    require_kana=require_kana,
                    allow_halfwidth=allow_halfwidth,
                )
            ):
                hits.append(
                    StringHit(
                        file_offset=offset,
                        byte_len=length,
                        text=text,
                        char_count=len(text),
                        jp_count=jp_count,
                        ascii_count=ascii_count,
                    )
                )
                offset = end
                continue

        offset += 1

    return hits


def scan_marker_nul(
    data: bytes | bytearray,
    *,
    marker: bytes = b"\x60\xfe\xfe",
    min_chars: int = 2,
    min_jp: int = 2,
    max_len: int = 400,
) -> list[StringHit]:
    """Find ``marker + Shift-JIS text + 0x00`` records (Ganbaride ``adt_*``).

    The marker is followed by the text and a NUL terminator. Chunks that do not
    decode entirely as printable Shift-JIS (binary data, opcodes) are rejected.
    ``file_offset`` points at the first text byte and ``prefix_offset`` at the
    marker.
    """
    hits: list[StringHit] = []
    size = len(data)
    position = 0

    while True:
        marker_at = bytes(data).find(marker, position)
        if marker_at < 0:
            break
        start = marker_at + len(marker)
        end = bytes(data).find(b"\x00", start)
        if end < 0 or end - start > max_len:
            position = marker_at + 1
            continue

        cursor = start
        chars: list[str] = []
        jp_count = 0
        ascii_count = 0
        valid = True
        while cursor < end:
            unit = decode_unit(data, cursor, end)
            if unit is None:
                valid = False
                break
            ch, unit_size = unit
            if not is_printable_char(ch):
                valid = False
                break
            chars.append(ch)
            if is_japanese_char(ch):
                jp_count += 1
            elif 0x20 <= ord(ch) <= 0x7E:
                ascii_count += 1
            cursor += unit_size

        text = "".join(chars)
        if (
            valid
            and cursor == end
            and len(text) >= min_chars
            and jp_count >= min_jp
            and is_plausible_text(text, jp_count=jp_count, ascii_count=ascii_count)
        ):
            hits.append(
                StringHit(
                    file_offset=start,
                    byte_len=end - start,
                    text=text,
                    char_count=len(text),
                    jp_count=jp_count,
                    ascii_count=ascii_count,
                    prefix_offset=marker_at,
                )
            )
            position = end + 1
            continue

        position = marker_at + 1

    return hits


def scan_raw_japanese(
    data: bytes | bytearray,
    *,
    min_chars: int = 4,
) -> list[StringHit]:
    """Find raw Shift-JIS runs without a length prefix.

    Used for diagnostics and for formats that are not length-prefixed. The
    returned ``byte_len`` is the byte size of the run and ``file_offset`` is the
    run start.
    """
    hits: list[StringHit] = []
    size = len(data)
    offset = 0

    while offset < size:
        start = offset
        chars: list[str] = []
        jp_count = 0
        ascii_count = 0
        while offset < size:
            unit = decode_unit(data, offset, size)
            if unit is None:
                break
            ch, unit_size = unit
            if not is_printable_char(ch):
                break
            chars.append(ch)
            if is_japanese_char(ch):
                jp_count += 1
            elif 0x20 <= ord(ch) <= 0x7E:
                ascii_count += 1
            offset += unit_size

        if offset > start and len(chars) >= min_chars and jp_count >= min_chars:
            text = "".join(chars)
            if len(set(text)) >= 3 or len(text) <= 4:
                hits.append(
                    StringHit(
                        file_offset=start,
                        byte_len=offset - start,
                        text=text,
                        char_count=len(chars),
                        jp_count=jp_count,
                        ascii_count=ascii_count,
                    )
                )
        elif offset == start:
            offset += 1

    return hits
