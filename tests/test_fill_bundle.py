from tools.nds_translate.bundle import build_bundle
from tools.nds_translate.fill import plan_fill
from tools.nds_translate.translations import Translation


def _manifest():
    return {
        "game": {"sha1": "abc"},
        "strings": [
            {"id": 0, "tm_key": "k0", "file": "a.paz/a.bin", "byte_len": 10, "original": "あ"},
            {"id": 1, "tm_key": "k1", "file": "a.paz/a.bin", "byte_len": 6, "original": "い"},
            {"id": 2, "tm_key": "k1", "file": "b.paz/b.bin", "byte_len": 4, "original": "い"},
        ],
        "copies": [
            {"paz": "a.paz", "paz_file_id": 7, "member": "a.bin", "member_offset": 100,
             "byte_len": 10, "tm_key": "k0", "format": "raw"},
            {"paz": "a.paz", "paz_file_id": 7, "member": "a.bin", "member_offset": 200,
             "byte_len": 6, "tm_key": "k1", "format": "marker+nul", "prefix_offset": 197},
        ],
    }


def test_plan_fill_reuses_only_fitting_translations():
    existing = [
        Translation(id=0, tm_key="k0", translation="Hello", status="reviewed"),
        Translation(id=1, tm_key="k1", translation="Too long", status="reviewed"),
    ]
    reused, pending, stats = plan_fill(_manifest(), existing)

    assert stats["unique"] == 2
    assert [item.tm_key for item in reused] == ["k0"]
    assert [item["tm_key"] for item in pending] == ["k1"]
    # k1 appears with budgets 6 and 4: the minimum must win.
    assert pending[0]["budget"] == 4


def test_plan_fill_uses_minimum_id():
    existing = []
    _, pending, _ = plan_fill(_manifest(), existing)
    by_key = {item["tm_key"]: item for item in pending}
    assert by_key["k1"]["id"] == 1


def test_build_bundle_groups_patches(tmp_path):
    translations = [Translation(id=0, tm_key="k0", translation="Hello", status="reviewed")]
    result = build_bundle(_manifest(), translations, tmp_path)

    assert result["files"] == 1
    assert result["patches"] == 2
    assert result["translations"] == 1
    patches = (tmp_path / "patches.json").read_text(encoding="utf-8")
    assert '"file_id":7' in patches
    lines = (tmp_path / "translations.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert '"k": "k0"' in lines[0]
