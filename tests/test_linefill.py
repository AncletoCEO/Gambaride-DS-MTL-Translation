from tools.nds_translate.linefill import _glossary_fix, _split_query, _wrap_fullwidth
from tools.nds_translate.textfmt import FULLWIDTH_SPACE


def test_glossary_fix_does_not_duplicate_doctor_hades():
    assert _glossary_fix("Doctor Hades") == "Doctor Hades"
    assert _glossary_fix("Hades appears") == "Doctor Hades appears"
    assert _glossary_fix("Doctor Hades meets Hades") == "Doctor Hades meets Doctor Hades"


def test_wrap_fullwidth_respects_each_budget():
    lines = _wrap_fullwidth("HELLO WORLD THIS IS A TEST", [12, 12, 12])
    for line, budget in zip(lines, [12, 12, 12]):
        assert len(line.encode("shift_jis")) <= budget


def test_wrap_fullwidth_keeps_words_when_next_line_fits():
    lines = _wrap_fullwidth("ABC", [2, 10])
    assert lines[0] == FULLWIDTH_SPACE
    assert lines[1] == "ＡＢＣ"


def test_split_query_keeps_chunks_under_limit():
    text = " ".join(["word"] * 500)
    chunks = _split_query(text, limit=100)
    assert all(len(chunk) <= 100 for chunk in chunks)
    assert " ".join(chunks) == text
