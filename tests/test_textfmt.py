from tools.nds_translate.paz.ganbaride import _encode_payload
from tools.nds_translate.textfmt import FULLWIDTH_SPACE, fit_fullwidth, to_fullwidth


def test_to_fullwidth_maps_ascii_preserving_case():
    assert to_fullwidth("Hi there!") == "Ｈｉ" + FULLWIDTH_SPACE + "ｔｈｅｒｅ！"


def test_to_fullwidth_keeps_existing_fullwidth_text():
    assert to_fullwidth("ＴＨＩＳ　ＩＳ") == "ＴＨＩＳ　ＩＳ"


def test_to_fullwidth_drops_unsupported_characters():
    assert to_fullwidth("a_b@c") == "ａｂ＠ｃ"
    assert to_fullwidth("It's 50%:~") == "Ｉｔ\u2019ｓ" + FULLWIDTH_SPACE + "５０％\uff1a\u301c"


def test_fit_fullwidth_respects_byte_budget():
    text = "THIS IS A LONG TRANSLATION"
    fitted = fit_fullwidth(text, 10)
    encoded = fitted.encode("shift_jis")

    assert len(encoded) <= 10
    assert fitted == "ＴＨＩＳ"


def test_encode_payload_marker_is_fullwidth_and_same_size():
    entry = {"format": "marker+nul"}
    payload, error = _encode_payload(entry, "Hello world", 12)

    assert error == ""
    assert len(payload) == 12
    assert payload.decode("shift_jis").startswith("Ｈｅｌｌｏ")


def test_encode_payload_raw_stays_ascii():
    entry = {"format": "raw"}
    payload, error = _encode_payload(entry, "Hello", 8)

    assert error == ""
    assert payload == b"Hello   "


def test_encode_payload_overflow():
    entry = {"format": "raw"}
    payload, error = _encode_payload(entry, "Too long", 4)

    assert payload is None
    assert error == "overflow"
