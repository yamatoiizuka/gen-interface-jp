"""Regression checks for the optional small-text opsz range."""

import pytest
import uharfbuzz as hb

from font.variable_micro import OUTPUT, SOURCE
from font.variable_yaku import PUNCTUATION

pytestmark = pytest.mark.skipif(
    not (OUTPUT.exists() and SOURCE.exists()), reason="Build font.variable_micro first"
)


def test_original_range():
    base = hb.Font(hb.Face(SOURCE.read_bytes()))
    vf = hb.Font(hb.Face(OUTPUT.read_bytes()))
    axis = vf.face.axis_infos[1]
    assert (axis.tag, axis.min_value, axis.default_value, axis.max_value) == ("opsz", 8, 14, 32)
    assert vf.face.glyph_count == base.face.glyph_count
    for w in range(100, 801, 100):
        for o in (14, 23, 32):
            coords = {"wght": w, "opsz": o}
            base.set_variations(coords)
            vf.set_variations(coords)
            for gid in range(vf.face.glyph_count):
                assert vf.get_glyph_h_advance(gid) == base.get_glyph_h_advance(gid)


def test_micro_tracking():
    vf = hb.Font(hb.Face(OUTPUT.read_bytes()))
    for weight in range(100, 801, 100):
        for yaku in (50, 83, 100):
            def measure(opsz):
                vf.set_variations({"wght": weight, "opsz": opsz, "YAKU": yaku})
                return {
                    char: (vf.get_glyph_h_advance(gid), vf.get_glyph_extents(gid))
                    for char in (*PUNCTUATION, *"日漢字あいうカナ　〰", *map(chr, range(32, 127)))
                    for gid in [vf.get_nominal_glyph(ord(char))]
                }

            normal = measure(14)
            for opsz in range(8, 14):
                small = measure(opsz)
                for char, (width, box) in normal.items():
                    if char.isascii() or char == "〰" or (char in PUNCTUATION and yaku != 83):
                        assert small[char] == normal[char]
                        continue
                    scale = (14 - opsz) / 6
                    advance, left = (27, 13) if char in "日漢字　" else (40, 20)
                    extra = advance * scale
                    assert abs(small[char][0] - width - extra) <= 0.5
                    if box and box.width:
                        assert abs(small[char][1].x_bearing - box.x_bearing - left * scale) <= 1


def test_halt_keeps_micro_tracking_across_yaku():
    from test_variable_yaku import shape_halt

    vf = hb.Font(hb.Face(OUTPUT.read_bytes()))
    for weight in (100, 400, 800):
        for opsz in (8, 11):
            coords = {"wght": weight, "opsz": opsz}
            expected = shape_halt(vf, coords)
            for yaku in (50, 100):
                got = shape_halt(vf, {**coords, "YAKU": yaku})
                for char, (advance, ink) in expected.items():
                    assert abs(got[char][0] - advance) <= 1
                    assert abs(got[char][1] - ink) <= 2


@pytest.mark.parametrize("path", [SOURCE, OUTPUT])
def test_clamping_and_halt_at_all_knots(path):
    from scripts.verify_tracking import halt

    font = hb.Font(hb.Face(path.read_bytes()))
    for o in ((8, 14, 32) if path == OUTPUT else (14, 32)):
        for w in range(100, 801, 100):
            widths = []
            for y in (50, 83, 100):
                font.set_variations(dict(wght=w, opsz=o, YAKU=y))
                widths.append(halt(font))
            assert len(set(widths)) == 1
        for w, outside in ((100, 50), (800, 900)):
            for y in (50, 83, 100):
                def measure(weight):
                    font.set_variations(dict(wght=weight, opsz=o, YAKU=y))
                    return [(font.get_glyph_h_advance(g), font.get_glyph_extents(g))
                            for g in map(font.get_nominal_glyph, map(ord, "東あ。Aa"))]
                assert measure(w) == measure(outside)
