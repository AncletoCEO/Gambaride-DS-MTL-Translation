"""Ganbaride story-text encoding.

The story renderer maps only the characters listed in ``adv_font.bin``: kana,
digits, a limited kanji set and **full-width** Latin. ASCII renders as squares,
so translations must be converted to the supported full-width characters.
"""

from __future__ import annotations

FULLWIDTH_SPACE = "\u3000"

_PUNCTUATION = {
    ".": "\uff0e",
    ",": "\uff0c",
    "!": "\uff01",
    "?": "\uff1f",
    "-": "\u2212",
    "/": "\uff0f",
    "&": "\uff06",
    "+": "\uff0b",
    "(": "\uff08",
    ")": "\uff09",
    ":": "\uff1a",
    ";": "\uff1b",
    "'": "\u2019",
    '"': "\u201d",
    "%": "\uff05",
    "*": "",
    "#": "\uff03",
    "@": "\uff20",
    "[": "\uff08",
    "]": "\uff09",
    "{": "",
    "}": "",
    "<": "",
    ">": "",
    "=": "\uff1d",
    "_": "",
    "\\": "",
    "|": "",
    "~": "\u301c",
    "^": "",
    "`": "\u2019",
}


def to_fullwidth(text: str) -> str:
    """Map an ASCII translation to the characters supported by the story font."""
    output: list[str] = []
    for char in text:
        if char == " ":
            output.append(FULLWIDTH_SPACE)
        elif "A" <= char <= "Z":
            output.append(chr(0xFF21 + ord(char) - ord("A")))
        elif "a" <= char <= "z":
            output.append(chr(0xFF41 + ord(char) - ord("a")))
        elif "0" <= char <= "9":
            output.append(chr(0xFF10 + ord(char) - ord("0")))
        elif char in _PUNCTUATION:
            output.append(_PUNCTUATION[char])
        elif (
            0xFF01 <= ord(char) <= 0xFF5E
            or 0x3000 <= ord(char) <= 0x30FF
            or 0x4E00 <= ord(char) <= 0x9FFF
            or char in "\u2019\u201c\u201d"
        ):
            output.append(char)
        # anything else is dropped: the font has no glyph for it
    return "".join(output)


def fit_fullwidth(text: str, byte_budget: int) -> str:
    """Convert to full-width and trim to the byte budget (2 bytes per character)."""
    converted = to_fullwidth(text)
    max_chars = max(0, byte_budget // 2)
    if len(converted) <= max_chars:
        return converted
    cut = converted[:max_chars]
    space = cut.rfind(FULLWIDTH_SPACE)
    if space > 0:
        cut = cut[:space]
    return cut.rstrip(FULLWIDTH_SPACE)


def encode_entry(
    entry: dict[str, object], text: str, byte_len: int
) -> tuple[bytes | None, str]:
    """Encode one translation using the entry format.

    Returns ``(payload, error)`` with error ``""``, ``overflow`` or ``non_ascii``.
    """
    if entry.get("format") == "marker+nul":
        converted = fit_fullwidth(text, byte_len)
        try:
            encoded = converted.encode("shift_jis")
        except UnicodeEncodeError:
            return None, "non_ascii"
        if len(encoded) % 2:
            encoded += b" "
        if len(encoded) > byte_len:
            return None, "overflow"
        pad = byte_len - len(encoded)
        payload = encoded + FULLWIDTH_SPACE.encode("shift_jis") * (pad // 2)
        if pad % 2:
            payload += b" "
        return payload, ""

    try:
        encoded = text.encode("ascii")
    except UnicodeEncodeError:
        return None, "non_ascii"
    if len(encoded) > byte_len:
        return None, "overflow"
    return encoded + b" " * (byte_len - len(encoded)), ""
