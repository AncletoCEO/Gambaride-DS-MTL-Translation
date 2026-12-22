from __future__ import annotations

import json
import os
import struct
from pathlib import Path

import pytest

from tools.nds_translate.paz.add import read_member
from tools.nds_translate.paz.ganbaride import iter_paz_archives
from tools.nds_translate.rom import Rom
from tools.nds_translate.spr3d import parse_spr3d
from tools.nds_translate.tex import parse

ROM_CANDIDATES = (
    os.environ.get("GANBARIDE_ROM"),
    r"C:\repos\nds\5136 - Kamen Rider Battle - Ganbaride Card Battle Taisen (J)(Caravan).nds",
)


def _parse_spr2d(data: bytes) -> list[list[tuple[int, int, int, int, int, int]]]:
    count = struct.unpack_from("<I", data, 12)[0]
    offsets = struct.unpack_from(f"<{count}I", data, struct.unpack_from("<I", data, 16)[0])
    records = []
    for offset in offsets:
        quad_count, quad_offset = struct.unpack_from("<II", data, offset)
        quads = []
        for index in range(quad_count):
            entry = data[quad_offset + index * 14 : quad_offset + (index + 1) * 14]
            x, y, w, h = struct.unpack_from("<hhhh", entry, 0)
            tile_word = struct.unpack_from("<H", entry, 12)[0]
            tile_index = tile_word & 0x3FF
            u = (tile_index % 32) * 8
            v = (tile_index // 32) * 8
            quads.append((x, y, w, h, u, v))
        records.append(quads)
    return records


@pytest.fixture(scope="module")
def ctx():
    rom_path = None
    for candidate in ROM_CANDIDATES:
        if candidate and Path(candidate).exists():
            rom_path = Path(candidate)
            break
    if rom_path is None:
        pytest.skip("original Ganbaride ROM not available")

    rom = Rom(str(rom_path))
    archives = {}
    for rom_file, add, members in iter_paz_archives(rom):
        archives[rom_file.name] = (add, set(members))

    patches = json.loads(
        (Path(__file__).resolve().parents[1] / "data/ganbaride/texture-patches.json").read_text(
            encoding="utf-8"
        )
    )["patches"]
    edits: dict[tuple[str, str], list[tuple[int, int]]] = {}
    for entry in patches:
        edits.setdefault((entry["paz"], entry["member"]), []).extend(
            (int(offset), int(value)) for offset, value in entry["bytes"]
        )

    def read_original(paz: str, member: str) -> bytes:
        add, members = archives[paz]
        if member not in members:
            raise AssertionError(f"missing member {paz}/{member}")
        return read_member(add, member)

    def read_patched(paz: str, member: str) -> bytes:
        raw = bytearray(read_original(paz, member))
        for offset, value in edits.get((paz, member), []):
            assert 0 <= offset < len(raw)
            raw[offset] = value
        return bytes(raw)

    return {
        "original": read_original,
        "patched": read_patched,
        "edits": edits,
    }


def _quad_rects(records):
    rects = []
    for record in records:
        for quad in record:
            if hasattr(quad, "rect"):
                rects.append(quad.rect)
            else:
                _x, _y, w, h, u, v = quad
                rects.append((u, v, abs(w), abs(h)))
    return rects


CRITICAL_ASSETS = (
    ("fk_gm_m2d.paz", "select2D.spr2d", "select2D.char", "spr2d"),
    ("ycard.paz", "menu_card.spr3d", "menu_card.tex", "spr3d"),
    ("ycard.paz", "menu_card2.spr3d", "menu_card2.tex", "spr3d"),
    ("ads_00.paz", "story_map0.spr3d", "story_map0.tex", "spr3d"),
    ("pictwatch.paz", "photoview.spr3d", "photoview.tex", "spr3d"),
    ("yttl1.paz", "story_spr0.spr2d", "story_spr0.char", "spr2d"),
    ("fk_gm_m2d1.paz", "button3D.spr3d", "button3D.tex", "spr3d"),
    ("adv_cmn0.paz", "spotname01.spr3d", "spotname01.tex", "spr3d"),
    ("dm_eff_demo_new.paz", "new_ver.spr3d", "new_ver.tex", "spr3d"),
)


def test_critical_sprite_uv_bounds_against_texture(ctx):
    for paz, sprite, texture, kind in CRITICAL_ASSETS:
        tex = parse(ctx["patched"](paz, texture))
        raw = ctx["patched"](paz, sprite)
        records = _parse_spr2d(raw) if kind == "spr2d" else parse_spr3d(raw)
        for u, v, width, height in _quad_rects(records):
            assert 0 <= u and 0 <= v, (paz, sprite, u, v)
            assert u + width <= tex.width, (paz, sprite, u, width, tex.width)
            assert v + height <= tex.height, (paz, sprite, v, height, tex.height)


def test_select2d_digits_preserved(ctx):
    old = parse(ctx["original"]("fk_gm_m2d.paz", "select2D.char"))
    new = parse(ctx["patched"]("fk_gm_m2d.paz", "select2D.char"))
    records = _parse_spr2d(ctx["original"]("fk_gm_m2d.paz", "select2D.spr2d"))
    digit_rects = []
    for record_index in range(30, 39):
        _x, _y, w, h, u, v = records[record_index][2]
        digit_rects.append((u, v, abs(w), abs(h)))
    assert len(digit_rects) == 9
    for u, v, width, height in digit_rects:
        for yy in range(v, v + height):
            for xx in range(u, u + width):
                assert new.index_at(xx, yy) == old.index_at(xx, yy)


def test_menu_card_icons_preserved(ctx):
    old = parse(ctx["original"]("ycard.paz", "menu_card.tex"))
    new = parse(ctx["patched"]("ycard.paz", "menu_card.tex"))
    for yy in range(96, 112):
        for xx in range(72, 100):
            assert new.index_at(xx, yy) == old.index_at(xx, yy)
    changed = any(
        new.index_at(x, y) != old.index_at(x, y)
        for y in range(96, 112)
        for x in range(0, 20)
    )
    assert changed


def test_photoview_icon_preserved(ctx):
    old = parse(ctx["original"]("pictwatch.paz", "photoview.tex"))
    new = parse(ctx["patched"]("pictwatch.paz", "photoview.tex"))
    for yy in range(32, 48):
        for xx in range(152, 168):
            assert new.index_at(xx, yy) == old.index_at(xx, yy)
    for u, v, width, height in ((32, 32, 24, 16), (56, 32, 32, 16), (88, 32, 64, 16)):
        assert any(
            new.index_at(x, y) != old.index_at(x, y)
            for y in range(v, v + height)
            for x in range(u, u + width)
        )


def test_story_spr0_set_clears_right_sprite(ctx):
    new = parse(ctx["patched"]("yttl1.paz", "story_spr0.char"))
    old = parse(ctx["original"]("yttl1.paz", "story_spr0.char"))
    for yy in range(0, 16):
        for xx in range(216, 240):
            assert new.index_at(xx, yy) == 0
    assert any(
        new.index_at(x, y) != old.index_at(x, y)
        for y in range(0, 16)
        for x in range(192, 216)
    )


def test_story_map0_missing_labels_translated(ctx):
    old = parse(ctx["original"]("ads_00.paz", "story_map0.tex"))
    new = parse(ctx["patched"]("ads_00.paz", "story_map0.tex"))
    for u, v, width, height in ((204, 92, 30, 12), (64, 116, 20, 12)):
        assert any(
            new.index_at(x, y) != old.index_at(x, y)
            for y in range(v, v + height)
            for x in range(u, u + width)
        )
    records = parse_spr3d(ctx["patched"]("ads_00.paz", "story_map0.spr3d"))
    rects = set(_quad_rects(records))
    assert (204, 92, 30, 12) in rects


def test_menu_card2_record_buttons_aligned(ctx):
    old = parse(ctx["original"]("ycard.paz", "menu_card2.tex"))
    new = parse(ctx["patched"]("ycard.paz", "menu_card2.tex"))
    records = parse_spr3d(ctx["patched"]("ycard.paz", "menu_card2.spr3d"))
    assert any(q.rect == (160, 240, 32, 16) for q in records[95])
    assert any(q.rect == (160, 240, 32, 16) for q in records[96])
    assert any(q.rect == (208, 240, 48, 16) for q in records[94])
    assert any(
        new.index_at(x, y) != old.index_at(x, y)
        for y in range(60, 72)
        for x in range(204, 224)
    )


def test_spotname01_spr3d_hides_shared_suffix_cells(ctx):
    records = parse_spr3d(ctx["patched"]("adv_cmn0.paz", "spotname01.spr3d"))
    for record_index in (89, 92, 93):
        hidden = [
            q
            for q in records[record_index]
            if q.rect in ((24, 128, 12, 12), (112, 152, 13, 12))
        ]
        assert len(hidden) == 2
        assert all(abs(q.x) > 256 for q in hidden)
    hidden = [q for q in records[109] if q.rect == (52, 96, 4, 8)]
    assert len(hidden) == 1 and abs(hidden[0].x) > 256
    old = parse(ctx["original"]("adv_cmn0.paz", "spotname01.tex"))
    new = parse(ctx["patched"]("adv_cmn0.paz", "spotname01.tex"))
    for u, v, width, height in ((0, 96, 68, 8), (68, 96, 51, 8)):
        assert any(
            new.index_at(x, y) != old.index_at(x, y)
            for y in range(v, v + height)
            for x in range(u, u + width)
        )


def test_card_tradewin_and_mes_scan_residuals_removed(ctx):
    new_card = parse(ctx["patched"]("ycard.paz", "card_tradewin.tex"))
    for y in range(192, 240):
        for x in range(112, 128):
            assert new_card.index_at(x, y) == 0
            assert new_card.alpha_at(x, y) == 0

    new_mes = parse(ctx["patched"]("ycard.paz", "mes_scan.tex"))
    for u, v, width, height in ((232, 16, 24, 16), (248, 32, 8, 24)):
        for y in range(v, v + height):
            for x in range(u, u + width):
                assert new_mes.index_at(x, y) == 0


def test_button3d_binder_preserves_neighbour_boxes(ctx):
    old = parse(ctx["original"]("fk_gm_m2d1.paz", "button3D.tex"))
    new = parse(ctx["patched"]("fk_gm_m2d1.paz", "button3D.tex"))
    for y in range(144, 160):
        for x in range(232, 240):
            assert new.index_at(x, y) == old.index_at(x, y)
    assert any(
        new.index_at(x, y) != old.index_at(x, y)
        for y in range(144, 160)
        for x in range(192, 232)
    )


def test_patch_offsets_within_critical_members(ctx):
    critical_keys = {
        (paz, sprite) for paz, sprite, _tex, _kind in CRITICAL_ASSETS
    } | {
        (paz, texture) for paz, _sprite, texture, _kind in CRITICAL_ASSETS
    }
    for key, edits in ctx["edits"].items():
        if key not in critical_keys:
            continue
        paz, member = key
        try:
            raw = ctx["original"](paz, member)
        except AssertionError:
            continue
        for offset, value in edits:
            assert 0 <= offset < len(raw)
            assert 0 <= value <= 255
