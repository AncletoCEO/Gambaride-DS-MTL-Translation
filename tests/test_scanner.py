from __future__ import annotations

from tools.nds_translate.scanner import scan_prefixed, scan_raw_japanese


def jp(text: str) -> bytes:
    return text.encode("shift_jis")


def prefixed(text: str, length_delta: int = 0, suffix: bytes = b"\x00") -> bytes:
    payload = jp(text)
    return bytes([len(payload) + length_delta]) + payload + suffix


def test_prefixed_japanese_string() -> None:
    data = b"\x00" + prefixed("きさまが、シャドウのあいてとなる")
    hits = scan_prefixed(data)
    assert len(hits) == 1
    hit = hits[0]
    assert hit.file_offset == 1
    assert hit.byte_len == len(jp("きさまが、シャドウのあいてとなる"))
    assert hit.text == "きさまが、シャドウのあいてとなる"
    assert hit.jp_count == hit.char_count == 16


def test_prefixed_mixed_ascii_and_japanese() -> None:
    text = "OK こんにちは"
    data = prefixed(text)
    hits = scan_prefixed(data)
    assert len(hits) == 1
    assert hits[0].text == text
    assert hits[0].ascii_count == 3
    assert hits[0].jp_count == 5


def test_prefixed_punctuation_is_accepted() -> None:
    text = "かめんライダーか……。"
    data = prefixed(text)
    hits = scan_prefixed(data)
    assert len(hits) == 1
    assert hits[0].text == text


def test_prefix_mismatch_is_rejected() -> None:
    data = prefixed("こんにちは", length_delta=1)
    assert scan_prefixed(data) == []


def test_control_byte_is_rejected() -> None:
    payload = jp("こんにちは")
    data = bytes([len(payload) + 1]) + payload[:4] + b"\x00" + payload[4:]
    assert scan_prefixed(data) == []


def test_too_few_japanese_characters_is_rejected() -> None:
    data = prefixed("AB")
    assert scan_prefixed(data) == []


def test_raw_japanese_run() -> None:
    data = b"\x00\x00" + jp("ありがとうございます") + b"\x00"
    hits = scan_raw_japanese(data)
    assert len(hits) == 1
    assert hits[0].file_offset == 2
    assert hits[0].text == "ありがとうございます"
