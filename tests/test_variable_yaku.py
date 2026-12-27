"""Check the optional PNWD profile against the original two-axis VF."""

import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from font.build import PALT_FEATURE_CHARS
from font.variable_yaku import DEFAULT, OUTPUT, PUNCTUATION, PUNCTUATION_AXIS, SOURCE

pytestmark = pytest.mark.skipif(
    not (OUTPUT.exists() and SOURCE.exists()), reason="Build font.variable_yaku first"
)


def test_yaku_default():
    base = hb.Font(hb.Face(SOURCE.read_bytes()))
    vf = hb.Font(hb.Face(OUTPUT.read_bytes()))
    axis = vf.face.axis_infos[-1]
    assert (axis.tag, axis.min_value, axis.default_value, axis.max_value) == (PUNCTUATION_AXIS, 50, 83, 100)
    assert len(PUNCTUATION) == 42
    assert base.face.glyph_count + 8 == vf.face.glyph_count
    for opsz in (14, 32):
        for weight in range(100, 801, 100):
            coords = {"wght": weight, "opsz": opsz}
            base.set_variations(coords)
            vf.set_variations(coords)
            for gid in range(base.face.glyph_count):
                assert vf.get_glyph_h_advance(gid) == base.get_glyph_h_advance(gid)
            for char in PALT_FEATURE_CHARS:
                gid = base.get_nominal_glyph(ord(char))
                assert vf.get_glyph_extents(gid) == base.get_glyph_extents(gid)


def test_yaku_spacing():
    vf = hb.Font(hb.Face(OUTPUT.read_bytes()))
    for weight in range(100, 801, 100):
        for opsz in (14, 23, 32):
            def measure(value):
                vf.set_variations({"wght": weight, "opsz": opsz, PUNCTUATION_AXIS: value})
                return {
                    char: (vf.get_glyph_h_advance(gid), vf.get_glyph_extents(gid))
                    for char in (*PALT_FEATURE_CHARS, "A", ".", "日")
                    for gid in [vf.get_nominal_glyph(ord(char))]
                }

            low, mid, normal, high, full = map(measure, (50, 66.5, DEFAULT, 91.5, 100))
            for char in "A.日〒＃＄＆＊￥":
                assert low[char] == normal[char] == full[char]
            for char in PUNCTUATION:
                start, end = low[char][0], full[char][0]
                assert end == 2048
                assert start == 1024
                assert abs(2 * mid[char][0] - start - normal[char][0]) <= 2
                assert abs(2 * high[char][0] - normal[char][0] - end) <= 2
                box = low[char][1]
                assert 0 <= box.x_bearing <= start - box.width
                # HarfBuzz rounds the two bounding edges independently.
                widths = [m[char][1].width for m in (low, normal, full)]
                assert max(widths) - min(widths) <= 1


def test_yaku_changes_only_horizontal_phantoms():
    with TTFont(OUTPUT) as vf:
        cmap = vf.getBestCmap()
        for char in PUNCTUATION:
            tuples = vf["gvar"].variations[cmap[ord(char)]]
            yaku = [t for t in tuples if PUNCTUATION_AXIS in t.axes]
            assert len(yaku) == 4
            for t in yaku:
                assert not any(t.coordinates[:-4])
                assert not any(t.coordinates[-2:])
                assert all(delta[1] == 0 for delta in t.coordinates[-4:-2])


def shape_halt(font, coords):
    font.set_variations(coords)
    result = {}
    for char in PUNCTUATION:
        buf = hb.Buffer()
        buf.add_str(char)
        buf.guess_segment_properties()
        hb.shape(font, buf, {"halt": True})
        gid = buf.glyph_infos[0].codepoint
        pos = buf.glyph_positions[0]
        ink = font.get_glyph_extents(gid).x_bearing + pos.x_offset
        result[char] = (pos.x_advance, ink)
    return result


def test_halt_is_independent_of_yaku():
    base = hb.Font(hb.Face(SOURCE.read_bytes()))
    vf = hb.Font(hb.Face(OUTPUT.read_bytes()))
    for weight in (100, 400, 800):
        for opsz in (14, 23, 32):
            coords = {"wght": weight, "opsz": opsz}
            expected = shape_halt(base, coords)
            assert shape_halt(vf, coords) == expected
            for yaku in (50, 66.5, 91.5, 100):
                got = shape_halt(vf, {**coords, PUNCTUATION_AXIS: yaku})
                for char, (advance, ink) in expected.items():
                    # The advance and each ink edge round independently.
                    assert abs(got[char][0] - advance) <= 1
                    assert abs(got[char][1] - ink) <= 2


def test_vertical_copies():
    from font.variable_yaku import alternates, position_values, substitution_tables

    with TTFont(SOURCE) as base, TTFont(OUTPUT) as vf:
        regions = vf["GDEF"].table.VarStore.VarRegionList.Region
        for region in regions:
            if region.VarRegionAxis[-1].PeakCoord:
                assert regions.count(region) == 1
        cmap = base.getBestCmap()
        old = {src for m in substitution_tables(base, {"vert", "vrt2"}) for src in m}
        targets = {cmap[ord(c)] for c in PUNCTUATION} - old
        assert len(targets) == 8
        copies = {src: src + ".vert" for src in targets}
        assert vf.getGlyphOrder()[:len(base.getGlyphOrder())] == base.getGlyphOrder()
        assert set(copies.values()).isdisjoint(vf.getBestCmap().values())
        for tag in ("vert", "vrt2"):
            mappings = {k: v for m in substitution_tables(vf, {tag}) for k, v in m.items()}
            assert copies.items() <= mappings.items()
        ss09 = alternates(vf)
        for src, dst in copies.items():
            assert ss09[dst] == ss09[src]
            assert vf["vmtx"][dst] == vf["vmtx"][src]
            for term in vf["gvar"].variations[dst]:
                assert term.coordinates[-4] == term.coordinates[-3]
        for tag in ("halt", "vhal"):
            _, values = position_values(vf, tag)
            for src, dst in copies.items():
                assert values.get(src) == values.get(dst)


@pytest.mark.parametrize("weight", [100, 400, 800])
def test_vertical_tracking_survives_body_scaling(weight):
    vf = hb.Font(hb.Face(OUTPUT.read_bytes()))
    for size, full in ((14, 1911), (32, 1894)):
        for yaku in (50, 60, 66.5, 70, 83, 90, 100):
            vf.set_variations({"wght": weight, "opsz": size, PUNCTUATION_AXIS: yaku})
            half_offsets = []
            for features in ({}, {"vhal": True}, {"ss09": True}, {"ss09": True, "vhal": True}):
                buf = hb.Buffer()
                buf.add_str("（‧")
                buf.direction, buf.script, buf.language = "ttb", "hani", "ja"
                hb.shape(vf, buf, features)
                cut = 947 if features else 1894 * (100 - yaku) / 100
                # GPOS vert and vhal round separately between knots.
                tolerance = 1 if features == {"vhal": True} and yaku == 66.5 else .5
                for pos, height in zip(buf.glyph_positions, (full, 2048), strict=True):
                    assert abs(-pos.y_advance - (height - cut)) <= tolerance
                if features:
                    half_offsets.append(tuple(p.y_offset for p in buf.glyph_positions))
            vhal, ss09, both = half_offsets
            assert ss09 == both
            for a, b in zip(vhal, ss09, strict=True):
                assert abs(a - b) <= (1 if yaku == 66.5 else 0)


def test_vertical_body_position():
    from font.variable_yaku import position_values

    base = hb.Font(hb.Face(SOURCE.read_bytes()))
    vf = hb.Font(hb.Face(OUTPUT.read_bytes()))
    with TTFont(SOURCE) as source:
        values = position_values(source, "vhal")[1]

    def shape(font):
        buf = hb.Buffer()
        buf.add_str("".join(sorted(PUNCTUATION)))
        buf.direction, buf.script, buf.language = "ttb", "hani", "ja"
        hb.shape(font, buf)
        return {i.cluster: (i.codepoint, p) for i, p in zip(buf.glyph_infos, buf.glyph_positions, strict=True)}

    for weight in (100, 400, 800):
        for size, tracking in ((14, 17), (32, 0)):
            base.set_variations(dict(wght=weight, opsz=size))
            reference = {}
            for cluster, (gid, pos) in shape(base).items():
                value = values.get(base.get_glyph_name(gid))
                if value and -pos.y_advance == 1894 + tracking:
                    reference[cluster] = pos.y_offset, value.YPlacement
            assert any(shift for _, shift in reference.values())
            for yaku in (50, 66.5, 83, 100):
                vf.set_variations({"wght": weight, "opsz": size, PUNCTUATION_AXIS: yaku})
                positions = shape(vf)
                for cluster, (origin, shift) in reference.items():
                    _, pos = positions[cluster]
                    assert abs(-pos.y_advance - (1894 * yaku / 100 + tracking)) <= 1
                    assert abs(pos.y_offset - origin - shift * (100 - yaku) / 50) <= 1
