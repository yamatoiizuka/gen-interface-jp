"""Check Japanese origins against the regenerated static faces, including vertical layout."""
from collections import Counter

import uharfbuzz as hb
from fontTools.ttLib import TTFont

from font.build import _vertical_body_glyphs
from font.noto_master import MASTER
from font.variable import GRID, VF, location, noto_positions
from font.variable_micro import OUTPUT as MICRO
from font.variable_yaku import OUTPUT as YAKU, substitution_tables


def shaped(font, chars, feature):
    buf = hb.Buffer()
    buf.add_codepoints(chars)
    buf.direction, buf.script, buf.language = "ttb", "hani", "ja"
    hb.shape(font, buf, {"vert": True, feature: True})
    return [(g.codepoint, p.x_offset, p.y_advance, p.y_offset) for g, p in zip(buf.glyph_infos, buf.glyph_positions)]


def non_body_origins(vf, names):
    """Only non-body origins depend on the interpolated ink maximum."""
    ends = [TTFont(path) for f, w, _, path in GRID if f["interOpsz"] == 14 and w in (100, 800)]
    result = {}
    for name in names - _vertical_body_glyphs(vf):
        glyphs = [font["glyf"][name] for font in ends]
        peaks = [{i for i, (_, y) in enumerate(getattr(g, "coordinates", ())) if y == g.yMax}
                 for g in glyphs]
        limit = 2 if peaks[0] and peaks[0].isdisjoint(peaks[1]) else 1
        origins = [getattr(g, "yMax", 0) + font["vmtx"][name][1]
                   for g, font in zip(glyphs, ends, strict=True)]
        result[vf.getGlyphID(name)] = (*origins, limit)
    for font in ends:
        font.close()
    return result


def verify(source):
    with TTFont(MASTER) as master, TTFont(source) as vf:
        names = set(master.getGlyphOrder())
        copies = {vf.getGlyphID(dst): vf.getGlyphID(src)
                  for mapping in substitution_tables(vf, {"vert"})
                  for src, dst in mapping.items() if dst == src + ".vert" and dst not in names}
        ends = non_body_origins(vf, names)
        ids = [vf.getGlyphID(n) for n in names]
        chars = sorted(cp for cp, name in vf.getBestCmap().items() if name in names)
    variable = hb.Font(hb.Face(source.read_bytes()))
    print(source.parent.name, "glyphs", len(ids), "codepoints", len(chars))
    positions = noto_positions()
    failures = 0
    for family, w, _, path in GRID:
        variable.set_variations(location(family, w))
        static = hb.Font(hb.Face(path.read_bytes()))
        origins = Counter(abs(variable.get_glyph_v_origin(i)[1] - static.get_glyph_v_origin(i)[1])
                          for i in ids)
        advances = sum(variable.get_glyph_v_advance(i) != static.get_glyph_v_advance(i)
                       or variable.get_glyph_h_advance(i) != static.get_glyph_h_advance(i) for i in ids)
        failures += advances
        # Even for a changing peak, require the exact endpoint interpolation.
        allowed = {}
        if w not in (100, 800):
            for gid, (lo, hi, limit) in ends.items():
                expected = round(lo + positions[w] * (hi - lo))
                delta = expected - static.get_glyph_v_origin(gid)[1]
                assert abs(delta) <= limit, (gid, w, delta)
                allowed[gid] = delta
        failures += sum(variable.get_glyph_v_origin(i)[1] - static.get_glyph_v_origin(i)[1]
                        != allowed.get(i, 0) for i in ids)
        offsets = {}
        for feature in ("vert", "vhal", "ss09"):
            a = shaped(variable, chars, feature)
            b = shaped(static, chars, feature)
            distances = Counter()
            for x, y in zip(a, b, strict=True):
                if x[0] in copies:
                    # Compare ink edges: the copy has a fixed horizontal advance.
                    left = x[1] + variable.get_glyph_extents(x[0]).x_bearing
                    expected = y[1] + static.get_glyph_extents(y[0]).x_bearing
                    assert copies[x[0]] == y[0] and x[2] == y[2] and abs(left - expected) <= 1
                elif x[:3] != y[:3]:
                    raise SystemExit(f"Glyph/x_offset/y_advance: {source} {path} {feature} {x} {y}")
                failures += y[3] - x[3] != allowed.get(y[0], 0)
                distances[abs(x[3] - y[3])] += 1
            offsets[feature] = dict(distances)
        print(family["interOpsz"], w, advances, dict(origins), offsets)
    return failures


if __name__ == "__main__":
    if sum(verify(source) for source in (VF, YAKU, MICRO)):
        raise SystemExit(1)
