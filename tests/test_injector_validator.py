from __future__ import annotations

import hashlib

import pytest

from tools.nds_translate.injector import InjectionError, inject
from tools.nds_translate.manifest import tm_key
from tools.nds_translate.translations import Translation, validate_translations
from tools.nds_translate.validator import validate

ORIGINAL_TEXT = "こんにちは"
ORIGINAL_BYTES = ORIGINAL_TEXT.encode("shift_jis")
TEXT_OFFSET = 0x300
PREFIX_OFFSET = TEXT_OFFSET - 1


def make_rom() -> bytes:
    data = bytearray(b"\x00" * 0x400)
    data[PREFIX_OFFSET] = len(ORIGINAL_BYTES)
    data[TEXT_OFFSET : TEXT_OFFSET + len(ORIGINAL_BYTES)] = ORIGINAL_BYTES
    return bytes(data)


def make_manifest(rom: bytes) -> dict[str, object]:
    return {
        "schema": 1,
        "game": {"sha1": hashlib.sha1(rom).hexdigest(), "title": "TEST", "game_code": "TEST"},
        "source_lang": "ja",
        "target_lang": "en",
        "strings": [
            {
                "id": 0,
                "tm_key": tm_key(ORIGINAL_TEXT),
                "file": "_Data/Event/Script/test.dat",
                "file_id": 1,
                "file_offset": PREFIX_OFFSET,
                "rom_offset": TEXT_OFFSET,
                "prefix_offset": PREFIX_OFFSET,
                "byte_len": len(ORIGINAL_BYTES),
                "char_count": len(ORIGINAL_TEXT),
                "jp_count": len(ORIGINAL_TEXT),
                "ascii_count": 0,
                "original": ORIGINAL_TEXT,
                "control_tokens": [],
            }
        ],
    }


def translation(text: str, status: str = "reviewed") -> Translation:
    return Translation(
        id=0,
        tm_key=tm_key(ORIGINAL_TEXT),
        translation=text,
        status=status,
    )


def test_short_translation_is_padded() -> None:
    rom = make_rom()
    output, report = inject(rom, make_manifest(rom), [translation("HELLO")], strict=True)
    assert output[TEXT_OFFSET : TEXT_OFFSET + len(ORIGINAL_BYTES)] == b"HELLO     "
    assert report["written"] == 1
    assert report["changed_bytes"] == len(ORIGINAL_BYTES)


def test_exact_length_translation() -> None:
    rom = make_rom()
    output, _ = inject(rom, make_manifest(rom), [translation("HELLOHELLO")], strict=True)
    assert output[TEXT_OFFSET : TEXT_OFFSET + len(ORIGINAL_BYTES)] == b"HELLOHELLO"


def test_overflow_is_blocked() -> None:
    rom = make_rom()
    with pytest.raises(InjectionError) as error:
        inject(rom, make_manifest(rom), [translation("HELLOHELLO!")], strict=True)
    assert error.value.report["overflows"][0]["required"] == 11


def test_non_ascii_is_blocked() -> None:
    rom = make_rom()
    with pytest.raises(InjectionError) as error:
        inject(rom, make_manifest(rom), [translation("HELLOá")], strict=True)
    assert error.value.report["non_ascii"]


def test_missing_translation_strict_blocks() -> None:
    rom = make_rom()
    with pytest.raises(InjectionError) as error:
        inject(rom, make_manifest(rom), [], strict=True)
    assert error.value.report["missing"] == [0]


def test_missing_translation_tolerant_keeps_original() -> None:
    rom = make_rom()
    output, report = inject(rom, make_manifest(rom), [], strict=False)
    assert output == rom
    assert report["written"] == 0
    assert report["missing"] == [0]


def test_no_skip_preserves_original() -> None:
    rom = make_rom()
    skipped = translation("", status="skip")
    skipped.notes = "non-text"
    output, report = inject(rom, make_manifest(rom), [skipped], strict=True)
    assert output == rom
    assert report["skipped"] == [0]


def test_prefix_mismatch_blocks() -> None:
    rom = bytearray(make_rom())
    rom[PREFIX_OFFSET] = 99
    with pytest.raises(InjectionError) as error:
        inject(bytes(rom), make_manifest(bytes(rom)), [translation("HELLO")], strict=True)
    assert error.value.report["errors"][0]["type"] == "prefix_mismatch"


def test_validate_accepts_injected_rom() -> None:
    rom = make_rom()
    manifest = make_manifest(rom)
    output, _ = inject(rom, manifest, [translation("HELLO")], strict=True)
    report = validate(rom, output, manifest, [translation("HELLO")])
    assert report["ok"] is True
    assert report["validated_strings"] == 1


def test_validate_detects_change_outside_manifest() -> None:
    rom = make_rom()
    manifest = make_manifest(rom)
    output = bytearray(rom)
    output[0x100] ^= 0xFF
    report = validate(rom, bytes(output), manifest, [])
    assert report["ok"] is False
    assert report["out_of_manifest"]


def test_translation_validation_reports_coverage() -> None:
    rom = make_rom()
    report = validate_translations(make_manifest(rom), [translation("HELLO", "draft")])
    assert report["counts"]["draft"] == 1
    assert report["ok"] is True
    assert validate_translations(make_manifest(rom), [])["missing"] == [0]
