from tools.nds_translate.scanner import scan_marker_nul
from tools.nds_translate.translations import Translation, coverage_report

MARKER = b"\x60\xfe\xfe"


def test_scan_marker_nul_basic():
    text = "ここは".encode("shift_jis")
    data = b"\x00\x00" + MARKER + text + b"\x00\x02"
    hits = scan_marker_nul(data)

    assert len(hits) == 1
    assert hits[0].text == "ここは"
    assert hits[0].byte_len == len(text)
    assert hits[0].file_offset == 2 + len(MARKER)
    assert hits[0].prefix_offset == 2


def test_scan_marker_nul_rejects_control_bytes():
    data = MARKER + b"\x82\xb1\x01\x82\xcd" + b"\x00"
    assert scan_marker_nul(data) == []


def test_scan_marker_nul_multiple_records():
    one = MARKER + "ここは".encode("shift_jis") + b"\x00"
    two = MARKER + "ゲームセンター".encode("shift_jis") + b"\x00"
    data = one + b"\x02\x00" + two
    hits = scan_marker_nul(data)

    assert [hit.text for hit in hits] == ["ここは", "ゲームセンター"]
    assert hits[1].prefix_offset == len(one) + 2


def test_coverage_report_counts_overflow_as_pending():
    manifest = {
        "strings": [
            {"id": 0, "tm_key": "k0", "file": "adt_00.paz/adt_00.bin", "byte_len": 6},
            {"id": 1, "tm_key": "k1", "file": "adt_00.paz/adt_00.bin", "byte_len": 4},
        ],
        "copies": [
            {"member": "adt_00.bin"},
            {"member": "adt_00.bin"},
        ],
    }
    translations = [
        Translation(id=0, tm_key="k0", translation="Here", status="reviewed"),
        Translation(id=1, tm_key="k1", translation="Too long", status="reviewed"),
    ]
    report = coverage_report(manifest, translations)

    member = report["members"]["adt_00.bin"]
    assert member["unique"] == 2
    assert member["copies"] == 2
    assert member["overflow"] == 1
    assert member["percent"] == 50.0
    assert report["ok"] is False
