"""Regression checks for the optional small-text opsz range."""

import pytest
import uharfbuzz as hb

from fontTools.ttLib import TTFont

from font.build import PALT_FEATURE_CHARS
from font.variable_micro import OUTPUT, SOURCE, ccmp_sequences, kana_pairs
from font.variable_yaku import PUNCTUATION, PUNCTUATION_AXIS, alternates

pytestmark = pytest.mark.skipif(
    not (OUTPUT.exists() and SOURCE.exists()), reason="Build font.variable_micro first"
)


def test_micro_variants():
    with TTFont(OUTPUT) as font:
        kana = {n for seq, n in ccmp_sequences(font).items() if seq[-1] in (0x3099, 0x309A)}
        uvs = {n for t in font["cmap"].tables for pairs in getattr(t, "uvsDict", {}).values()
               for cp, n in pairs if n and chr(cp) in PALT_FEATURE_CHARS}
        assert (len(kana), len(uvs)) == (24, 8)
        variants = {target for base, target in alternates(font).items() if base in uvs}
        assert len(variants) == 4
        ids = {font.getGlyphID(n): 27 for n in kana | uvs | variants}
        cmap = font.getBestCmap()
        encoded = {cmap[cp] for cp in kana_pairs(font).values() if cp is not None}
        assert len(encoded) == 58
        ids.update({font.getGlyphID(n): 40 for n in encoded})
        assert all(r.platformID == 3 for r in font["name"].names)
    vf = hb.Font(hb.Face(OUTPUT.read_bytes()))
    for weight in range(100, 801, 100):
        def widths(size):
            vf.set_variations(dict(wght=weight, opsz=size))
            return [vf.get_glyph_h_advance(i) for i in ids]
        assert [a - b for a, b in zip(widths(8), widths(14), strict=True)] == list(ids.values())


def horizontal_metrics(vf, sequences, **features):
    buf = hb.Buffer()
    buf.add_str("".join(sequences))
    buf.direction, buf.script, buf.language = "ltr", "hani", "ja"
    hb.shape(vf, buf, {**features, "kern": False})
    assert len(buf.glyph_infos) == len(sequences)
    return [(p.x_advance, p.x_offset + vf.get_glyph_extents(g.codepoint).x_bearing)
            for g, p in zip(buf.glyph_infos, buf.glyph_positions, strict=True)]


def test_ss09_preserves_variant_spacing():
    with TTFont(OUTPUT) as font:
        ss09 = alternates(font)
        sequences = [chr(cp) + chr(vs) for table in font["cmap"].tables
                     for vs, pairs in getattr(table, "uvsDict", {}).items()
                     for cp, name in pairs if name in ss09]
    assert len(sequences) == 4
    vf = hb.Font(hb.Face(OUTPUT.read_bytes()))

    for weight in range(100, 801, 100):
        for yaku in (50, 83, 100):
            vf.set_variations({"wght": weight, "opsz": 8, PUNCTUATION_AXIS: yaku})
            assert horizontal_metrics(vf, sequences, ss09=True) == horizontal_metrics(
                vf, sequences, ss09=False)


def test_horizontal_ss09_matches_halt():
    vf = hb.Font(hb.Face(OUTPUT.read_bytes()))

    def measure(feature):
        return horizontal_metrics(vf, PALT_FEATURE_CHARS, **{feature: True})

    for weight in range(100, 801, 100):
        for size in range(8, 33):
            vf.set_variations({"wght": weight, "opsz": size, PUNCTUATION_AXIS: 83})
            expected = measure("ss09")
            assert measure("halt") == expected, (weight, size)
            for yaku in (50, 66.5, 91.5, 100):
                vf.set_variations({"wght": weight, "opsz": size, PUNCTUATION_AXIS: yaku})
                assert measure("ss09") == expected
                # The GPOS correction and advance round separately.
                for (aw, x), (bw, y) in zip(measure("halt"), expected, strict=True):
                    assert abs(aw - bw) <= 1 and abs(x - y) <= 2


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
                vf.set_variations({"wght": weight, "opsz": opsz, PUNCTUATION_AXIS: yaku})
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
                got = shape_halt(vf, {**coords, PUNCTUATION_AXIS: yaku})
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
                font.set_variations({"wght": w, "opsz": o, PUNCTUATION_AXIS: y})
                widths.append(halt(font))
            assert len(set(widths)) == 1
        for w, outside in ((100, 50), (800, 900)):
            for y in (50, 83, 100):
                def measure(weight):
                    font.set_variations({"wght": weight, "opsz": o, PUNCTUATION_AXIS: y})
                    return [(font.get_glyph_h_advance(g), font.get_glyph_extents(g))
                            for g in map(font.get_nominal_glyph, map(ord, "東あ。Aa"))]
                assert measure(w) == measure(outside)


def test_vertical_centering():
    vf = hb.Font(hb.Face(OUTPUT.read_bytes()))
    from font.variable_yaku import SOURCE as TWO_AXIS, position_values

    base = hb.Font(hb.Face(TWO_AXIS.read_bytes()))
    with TTFont(OUTPUT) as font:
        vertical = set(position_values(font, "vhal")[1])
    text = "".join(PUNCTUATION)
    widths = {c: vf.get_glyph_h_advance(vf.get_nominal_glyph(ord(c))) for c in text}
    for weight in (100, 400, 800):
        for size in (8, 14, 32):
            for yaku in (50, 83, 100):
                vf.set_variations({"wght": weight, "opsz": size, PUNCTUATION_AXIS: yaku})
                buf = hb.Buffer()
                buf.add_str(text)
                buf.direction, buf.script, buf.language = "ttb", "hani", "ja"
                hb.shape(vf, buf)
                count = 0
                for char, info, pos in zip(text, buf.glyph_infos, buf.glyph_positions, strict=True):
                    src = vf.get_nominal_glyph(ord(char))
                    dst = info.codepoint
                    if vf.get_glyph_name(dst) != vf.get_glyph_name(src) + ".vert":
                        continue
                    count += 1
                    left = vf.get_glyph_extents(dst).x_bearing + pos.x_offset
                    original = vf.get_glyph_extents(src).x_bearing - vf.get_glyph_h_advance(src) // 2
                    assert abs(left - original) <= 1
                    assert vf.get_glyph_h_advance(dst) == widths[char]
                    base.set_variations(dict(wght=weight, opsz=size))
                    cut = 1894 * (100 - yaku) / 100 if vf.get_glyph_name(dst) in vertical else 0
                    assert abs(pos.y_advance - base.get_glyph_v_advance(src) - cut) <= .5
                assert count == 8
