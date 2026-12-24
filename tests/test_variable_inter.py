"""Guard the delivery profile and the priority of overlapping CSS ranges."""

from io import BytesIO
from pathlib import Path

import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from font.build import INTER_VARIABLE
from font.variable_inter import (
    OUTPUT,
    REGULAR_LIMIT,
    inter_position,
    inter_weight,
    regular_error,
    regular_path,
    weight_map,
)
from webfont.variable import DEST, parse_range, plan


def test_weight_calibration():
    points = weight_map()
    assert all(points[x] == x for x in (-1, 0, 1))
    assert list(points) == sorted(points)
    assert list(points.values()) == sorted(points.values())
    assert [inter_weight(w) for w in (100, 150, 200, 400, 700, 750, 800)] == [
        125,
        162.5,
        200,
        400,
        700,
        737.5,
        775,
    ]


def test_google_rule_priority():
    requested = {ord(c) for c in "N A日点月"} | {0x10FFFF}
    rules = plan(requested)
    assert len(rules) == 125
    assert set().union(*(s for _, s in rules)) == requested
    assert ord("N") in rules[117][1] and ord(" ") in rules[119][1]
    assert {ord(c) for c in "日点月"} <= rules[118][1]
    assert {ord(c) for c in "N A"} <= rules[123][1]
    assert rules[124][1] == {0x10FFFF}
    for text, points in rules:
        assert points == requested & parse_range(text)


@pytest.mark.skipif(not OUTPUT.exists(), reason="Run font.variable_inter first")
def test_inter_axis_in_built_font():
    gen = hb.Font(hb.Face(OUTPUT.read_bytes()))
    axis = gen.face.axis_infos[0]
    assert [a.tag for a in gen.face.axis_infos] == ["wght", "opsz"]
    assert (axis.min_value, axis.default_value, axis.max_value) == (100, 400, 800)
    position, low, high = inter_position()
    assert (round(low, 4), round(high, 4)) == (0.9167, 0.705)
    for w in range(100, 801):
        gen.set_variations({"wght": w})
        assert abs(gen.get_var_coords_normalized()[0] - position(w)) <= 2 / 16384


@pytest.mark.skipif(not OUTPUT.exists(), reason="Run font.variable_inter first")
def test_weight_range_clamps_both_scripts():
    gen = hb.Font(hb.Face(OUTPUT.read_bytes()))
    inter = hb.Font(hb.Face(Path(INTER_VARIABLE).read_bytes()))

    def measure(font, w, char):
        font.set_variations({"wght": w})
        gid = font.get_nominal_glyph(ord(char))
        box = font.get_glyph_extents(gid)
        return font.get_glyph_h_advance(gid), box.x_bearing, box.width, box.height

    for inside, outside in ((100, 1), (800, 1000)):
        for char in "東あa":
            assert measure(gen, outside, char) == measure(gen, inside, char)
        # Latin stays within one unit of Inter at 125 and 775.
        for char in "aHg&":
            ours = measure(gen, inside, char)
            theirs = measure(inter, inter_weight(inside), char)
            assert all(abs(a - b) <= 1 for a, b in zip(ours, theirs))
    assert measure(gen, 100, "東") != measure(gen, 400, "東") != measure(gen, 800, "東")


def assert_endpoint_weight_spans(font):
    name = font.getBestCmap()[ord("東")]
    spans = sorted(
        t.axes["wght"]
        for t in font["gvar"].variations[name]
        if "wght" in t.axes
    )
    # Both peaks are axis endpoints. A peak inside the range would let the
    # Japanese weight fall back to Regular beyond it.
    assert spans == [(-1, -1, 0), (0, 1, 1)]


@pytest.mark.skipif(not OUTPUT.exists(), reason="Run font.variable_inter first")
def test_endpoint_weight_spans():
    for path in (OUTPUT, OUTPUT.with_suffix(".woff2")):
        with TTFont(path) as font:
            assert_endpoint_weight_spans(font)


@pytest.mark.skipif(
    not (OUTPUT.exists() and regular_path().exists()),
    reason="Run font.variable_direct and font.variable_inter first",
)
def test_regular_stays_near_the_static_master():
    font = TTFont(OUTPUT)
    ref = TTFont(regular_path())
    glyf = font["glyf"]
    worst = 0
    for name, other in zip(font.getGlyphOrder(), ref.getGlyphOrder(), strict=True):
        spans = [t.axes for t in font["gvar"].variations.get(name, [])]
        if glyf[name].numberOfContours <= 0 or any(len(a) > 1 for a in spans):
            continue
        base, _ = glyf._getCoordinatesAndControls(
            name, font["hmtx"].metrics, font["vmtx"].metrics
        )
        target, _ = ref["glyf"]._getCoordinatesAndControls(
            other, ref["hmtx"].metrics, ref["vmtx"].metrics
        )
        if len(base) != len(target):
            continue
        worst = max(worst, regular_error(base, target)[1])
    assert worst < REGULAR_LIMIT


def vertical(font, cp):
    buf = hb.Buffer()
    buf.add_str(chr(cp))
    buf.direction = "ttb"
    buf.script = "hani"
    buf.language = "ja"
    hb.shape(font, buf, {"vert": True, "vrt2": True})
    return [(p.x_offset, p.y_offset, p.y_advance) for p in buf.glyph_positions]


@pytest.mark.skipif(not (DEST / "vf.css").exists(), reason="Run webfont.variable first")
def test_variable_webfont_output():
    original = TTFont(OUTPUT)
    source = hb.Font(hb.Face(OUTPUT.read_bytes()))
    rules = plan(set(original.getBestCmap()))
    css = (DEST / "vf.css").read_text().splitlines()
    assert len(css) == len(rules) == 132
    for i, (text, points) in enumerate(rules):
        assert f"unicode-range:{text};" in css[i]
        assert "font-weight:100 800;" in css[i]
        with TTFont(DEST / f"{i:03}.woff2") as t:
            assert points <= set(t.getBestCmap())
            if ord("東") in points:
                assert_endpoint_weight_spans(t)
            assert {"vhea", "vmtx", "VVAR", "BASE"} <= set(t.keys())
            assert t["post"].formatType == 2
            assert t["avar"].segments == original["avar"].segments
            marks = points & {0x302A, 0x302B, 0x302C, 0x302D, 0x3099, 0x309A}
            if marks:
                data = BytesIO()
                t.flavor = None
                t.save(data)
                part = hb.Font(hb.Face(data.getvalue()))
                for cp in marks:
                    assert vertical(part, cp) == vertical(source, cp)
