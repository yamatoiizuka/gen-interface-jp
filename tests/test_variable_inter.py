"""Guard the delivery profile and the priority of overlapping CSS ranges."""

from io import BytesIO
from pathlib import Path

import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from font.build import INTER_VARIABLE
from font.variable_inter import OUTPUT, inter_weight, weight_map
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
    inter = hb.Font(hb.Face(Path(INTER_VARIABLE).read_bytes()))
    assert [a.tag for a in gen.face.axis_infos] == ["wght", "opsz"]
    for w in range(100, 801):
        gen.set_variations({"wght": w})
        inter.set_variations({"wght": inter_weight(w)})
        assert (
            gen.get_var_coords_normalized()[0] == inter.get_var_coords_normalized()[1]
        )


def assert_explicit_weight_spans(font):
    name = font.getBestCmap()[ord("東")]
    spans = sorted(
        t.axes["wght"]
        for t in font["gvar"].variations[name]
        if "wght" in t.axes
    )
    # CoreText attenuates both spans if the outer edge equals the peak
    # and fontTools omits intermediate coordinates during serialization.
    inter = hb.Font(hb.Face(Path(INTER_VARIABLE).read_bytes()))

    def peak(weight):
        inter.set_variations({"wght": inter_weight(weight)})
        return inter.get_var_coords_normalized()[1]

    assert spans == [(-1, peak(100), 0), (0, peak(800), 1)]


@pytest.mark.skipif(not OUTPUT.exists(), reason="Run font.variable_inter first")
def test_explicit_weight_spans():
    for path in (OUTPUT, OUTPUT.with_suffix(".woff2")):
        with TTFont(path) as font:
            assert_explicit_weight_spans(font)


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
                assert_explicit_weight_spans(t)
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
