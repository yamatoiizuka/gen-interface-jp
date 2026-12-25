"""Check Japanese origins against the regenerated static faces, including vertical layout."""
from collections import Counter
from io import BytesIO
from itertools import product

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import USE_MY_METRICS

from font.build import _vertical_body_glyphs
from font.noto_master import MASTER
from font.variable import GRID, VF, location, noto_positions
from font.variable_micro import OUTPUT as MICRO
from font.variable_yaku import OUTPUT as YAKU, position_values, substitution_tables


def shaped(font, chars, feature):
    buf = hb.Buffer()
    buf.add_codepoints(chars)
    buf.direction, buf.script, buf.language = "ttb", "hani", "ja"
    hb.shape(font, buf, {"vert": True, **dict.fromkeys(feature.split(), True)})
    return [(g.codepoint, p.x_offset, p.y_advance, p.y_offset) for g, p in zip(buf.glyph_infos, buf.glyph_positions)]


def non_body_origins(vf, names, size):
    """Only non-body origins depend on the interpolated ink maximum."""
    ends = [TTFont(path) for f, w, _, path in GRID if f["interOpsz"] == size and w in (100, 800)]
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


def verify_grid(source):
    """Exercise unencoded forms too, without changing the delivered cmap."""
    with TTFont(source) as font, TTFont(VF) as full:
        values = position_values(full, "vhal")[1]
        forms = {dst: src for mapping in substitution_tables(font, {"vert"})
                 for src, dst in mapping.items() if dst not in full.getReverseGlyphMap()}
        values.update({dst: values[src] for dst, src in forms.items() if src in values})
        assert values.keys() == position_values(font, "vhal")[1].keys()
        names = list(values)
        codes = list(range(0xF800, 0xF800 + len(names)))
        for table in font["cmap"].tables:
            if table.isUnicode() and table.format != 14:
                table.cmap.update(zip(codes, names, strict=True))
        data = BytesIO()
        font.save(data)
        reference_ids = [full.getGlyphID(forms.get(n, n)) for n in names]
        endpoints = {}
        for family, weight, _, path in GRID:
            if weight not in (100, 400, 800):
                continue
            with TTFont(path) as static:
                vhal = position_values(static, "vhal")[1]
                ends = {}
                for n in names:
                    base = forms.get(n, n)
                    height = static["vmtx"][base][0]
                    value = vhal[base]
                    ends[n] = height, height + value.YAdvance, value.YPlacement
                endpoints[weight, family["interOpsz"]] = ends
        axis = [a.axisTag for a in font["fvar"].axes].index("YAKU")
        for region in font["VVAR"].table.VarStore.VarRegionList.Region:
            assert region.VarRegionAxis[axis].PeakCoord == 0
        for name in names:
            for term in font["gvar"].variations[name]:
                if "YAKU" in term.axes:
                    assert not any(term.coordinates[-2:]), name
        dot = font.getBestCmap()[0x2027]
        components = getattr(font["glyf"][dot], "components", ())
        inherited = any(c.flags & USE_MY_METRICS for c in components)
    vf = hb.Font(hb.Face(data.getvalue()))
    reference = hb.Font(hb.Face(VF.read_bytes()))
    maxima = Counter()
    advance_errors = Counter()
    known = Counter()
    for w, o, y in product((100, 400, 800), (8, 14, 32), (50, 60, 70, 83, 90, 100)):
        reference.set_variations(dict(wght=w, opsz=o))
        vf.set_variations(dict(wght=w, opsz=o, YAKU=y))
        for mode in ("vert", "vhal", "ss09", "ss09 vhal"):
            rows = shaped(vf, codes, mode)
            for n, gid, (target, dx, ay, dy) in zip(names, reference_ids, rows, strict=True):
                height, half, shift = endpoints[w, max(o, 14)][n]
                assert height == -reference.get_glyph_v_advance(gid)
                fraction = (100 - y) / 50 if mode == "vert" else 1
                ext = vf.get_glyph_extents(target)
                ref = reference.get_glyph_extents(gid)
                x, top = reference.get_glyph_v_origin(gid)
                advance = -ay - (height - (height - half) * fraction)
                advance_errors[mode, y] = max(advance_errors[mode, y], round(abs(advance), 6))
                upper = -dy - ext.y_bearing - (top - ref.y_bearing - shift * fraction)
                left = dx + ext.x_bearing - (ref.x_bearing - x)
                # #44 removes the inherited component origin from both glyphs.
                if n == dot and inherited:
                    missing = shift if "ss09" in mode else round(shift * .34)
                    known[mode, missing] += 1
                    upper -= missing
                for key, delta in (("advance", advance), ("top", upper), ("left", left)):
                    maxima[mode, key] = max(maxima[mode, key], round(abs(delta), 6))
                assert max(abs(advance), abs(upper), abs(left)) <= 1, (
                    n, mode, w, o, y, advance, upper, left)
                if fraction == 1:
                    assert -ay == half
                if fraction == 0:
                    assert -ay == height
    print(source, "max advance error by mode and YAKU", dict(advance_errors))
    print(source, len(names), "x 54", dict(maxima), "#44", dict(known))


def verify(source):
    with TTFont(MASTER) as master, TTFont(source) as vf:
        names = set(master.getGlyphOrder())
        copies = {vf.getGlyphID(dst): vf.getGlyphID(src)
                  for mapping in substitution_tables(vf, {"vert"})
                  for src, dst in mapping.items() if dst == src + ".vert" and dst not in names}
        # Raw metrics always include the 83% base, even at YAKU 100.
        cuts = {}
        if source != VF:
            with TTFont(VF) as base:
                for n, v in position_values(base, "vhal")[1].items():
                    if n in names:
                        gid = vf.getGlyphID(n)
                        cuts[gid] = round(-v.YAdvance * .34), round(v.YPlacement * .34)
        ends = {size: non_body_origins(vf, names, size) for size in (14, 32)}
        ids = [vf.getGlyphID(n) for n in names]
        chars = sorted(cp for cp, name in vf.getBestCmap().items() if name in names)
    variable = hb.Font(hb.Face(source.read_bytes()))
    print(source.parent.name, "glyphs", len(ids), "codepoints", len(chars))
    positions = noto_positions()
    failures = 0
    for family, w, _, path in GRID:
        variable.set_variations(location(family, w))
        static = hb.Font(hb.Face(path.read_bytes()))
        deltas = {i: variable.get_glyph_v_origin(i)[1] + cuts.get(i, (0, 0))[1]
                     - static.get_glyph_v_origin(i)[1] for i in ids}
        origins = Counter(map(abs, deltas.values()))
        advances = sum(variable.get_glyph_v_advance(i) - cuts.get(i, (0, 0))[0] != static.get_glyph_v_advance(i)
                       or variable.get_glyph_h_advance(i) != static.get_glyph_h_advance(i) for i in ids)
        failures += advances
        # Even for a changing peak, require the exact endpoint interpolation.
        allowed = {}
        if w not in (100, 800):
            for gid, (lo, hi, limit) in ends[family["interOpsz"]].items():
                expected = round(lo + positions[w] * (hi - lo))
                delta = expected - static.get_glyph_v_origin(gid)[1]
                assert abs(delta) <= limit, (gid, w, delta)
                allowed[gid] = delta
        failures += sum(delta != allowed.get(i, 0) for i, delta in deltas.items())
        # At 100 the vertical advance is static. Compare horizontal
        # centering at 83, where horizontal spacing matches the static face.
        if source != VF:
            variable.set_variations(dict(location(family, w), YAKU=100))
            full = shaped(variable, chars, "vert")
            variable.set_variations(dict(location(family, w), YAKU=83))
        offsets = {}
        for feature in ("vert", "vhal", "ss09"):
            a = shaped(variable, chars, feature)
            b = shaped(static, chars, feature)
            distances = Counter()
            for index, (x, y) in enumerate(zip(a, b, strict=True)):
                if source != VF and feature == "vert":
                    assert full[index][0] == x[0] and full[index][2] == y[2]
                    if y[0] in cuts:
                        removed, shift = cuts[y[0]]
                        x = x[0], x[1], x[2] - removed, x[3] - shift
                if x[0] in copies:
                    # Compare ink edges: the copy has a fixed horizontal advance.
                    left = x[1] + variable.get_glyph_extents(x[0]).x_bearing
                    expected = y[1] + static.get_glyph_extents(y[0]).x_bearing
                    assert copies[x[0]] == y[0] and x[2] == y[2]
                    assert abs(left - expected) <= 1, (x, y, feature, left, expected)
                elif x[:3] != y[:3]:
                    raise SystemExit(f"Glyph/x_offset/y_advance: {source} {path} {feature} {x} {y}")
                failures += y[3] - x[3] != allowed.get(y[0], 0)
                distances[abs(x[3] - y[3])] += 1
            offsets[feature] = dict(distances)
        print(family["interOpsz"], w, advances, dict(origins), offsets)
    return failures


if __name__ == "__main__":
    for source in (YAKU, MICRO):
        verify_grid(source)
    if sum(verify(source) for source in (VF, YAKU, MICRO)):
        raise SystemExit(1)
