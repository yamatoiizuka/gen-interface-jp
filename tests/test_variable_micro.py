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
