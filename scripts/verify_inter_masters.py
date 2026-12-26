"""Compare the eight Inter knots with static Gen's Inter and the compatible direct instances."""
from concurrent.futures import ProcessPoolExecutor
from string import ascii_letters

import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.varLib.models import supportScalar

from font.noto_master import latin_names
from font.variable import GRID, location, signature
from font.variable_direct import master_path
from font.variable_inter import OUTPUT


def instantiate(font, names, loc):
    glyf = font["glyf"]

    def depth(n):
        return glyf[n].getCompositeMaxpValues(glyf).maxComponentDepth if glyf[n].isComposite() else 0

    hm, vm = font["hmtx"].metrics, font["vmtx"].metrics
    for n in sorted(names, key=depth):
        base, ctrl = glyf._getCoordinatesAndControls(n, hm, vm)
        coords = base.copy()
        for variation in font["gvar"].variations[n]:
            factor = supportScalar(loc, variation.axes)
            if factor:
                variation.calcInferredDeltas(base, ctrl.endPts)
                coords += GlyphCoordinates(variation.coordinates) * factor
        coords.toInt()
        glyf._setCoordinates(n, coords, hm, vm)


def kern(font):
    # Isolate positioning from advance widths, with ligatures disabled.
    buf = hb.Buffer()
    buf.add_str(" ".join(a + b for a in ascii_letters for b in ascii_letters))
    buf.guess_segment_properties()
    hb.shape(font, buf, {"liga": False, "calt": False, "kern": True})
    return [p.x_advance - font.get_glyph_h_advance(g.codepoint)
            for g, p in zip(buf.glyph_infos, buf.glyph_positions, strict=True)]


def check(args):
    path, (family, w, _, static_path) = args
    font = TTFont(path)
    names = latin_names(font)
    gen = hb.Font(hb.Face(path.read_bytes()))
    gen.set_variations(location(family, w))
    instantiate(font, names, dict(zip(("wght", "opsz"), gen.get_var_coords_normalized())))
    static = TTFont(static_path)
    direct = TTFont(master_path(static_path))
    errors = {"advance": [], "control": [], "direct": [], "curve": []}
    composite_errors = 0
    glyph_sets = [f.getGlyphSet() for f in (font, static)]

    def bounds(glyphs, name):
        pen = BoundsPen(glyphs)
        glyphs[name].draw(pen)
        return pen.bounds

    for n in names:
        gid = font.getGlyphID(n)
        # _setCoordinates reconstructs vmtx from both gvar phantoms.
        # Compare the origin, since different outlines can have different yMax.
        height, top = static["vmtx"][n]
        origin = getattr(static["glyf"][n], "yMax", 0) + top
        advance, bearing = font["vmtx"][n]
        assert (advance, getattr(font["glyf"][n], "yMax", 0) + bearing) == (height, origin), (n, w)
        assert -gen.get_glyph_v_advance(gid) == height, (n, w)
        assert gen.get_glyph_v_origin(gid)[1] == origin, (n, w)
        actual = gen.get_glyph_h_advance(gid)
        errors["advance"].append((abs(actual - direct["hmtx"][n][0]), n))
        c = font["glyf"][n].getCoordinates(font["glyf"])[0]
        assert signature(font["glyf"][n]) == signature(direct["glyf"][n]), (n, w)
        assert bool(c) == bool(static["glyf"][n].numberOfContours), (n, w)
        if not c:
            continue
        points = static["glyf"][n].getCoordinates(static["glyf"])[0].copy()
        points.translate((static["hmtx"][n][1] - static["glyf"][n].xMin, 0))
        box = max(abs(x - y) for x, y in zip(c.calcBounds(), points.calcBounds()))
        errors["control"].append((box, n))
        box = max(abs(x - y) for x, y in zip(*(bounds(gs, n) for gs in glyph_sets)))
        errors["curve"].append((box, n))
        points = direct["glyf"][n].getCoordinates(direct["glyf"])[0].copy()
        points.translate((direct["hmtx"][n][1] - direct["glyf"][n].xMin, 0))
        error = max(abs(x - y) for x, y in zip(c.array, points.array, strict=True))
        errors["direct"].append((error, n))
        if error > 1 and font["glyf"][n].isComposite():
            composite_errors += 1
    ref = hb.Font(hb.Face(master_path(static_path).read_bytes()))
    positioning = max(abs(x - y) for x, y in zip(kern(gen), kern(ref), strict=True))
    return (path.parent.name, family["interOpsz"], w, positioning,
            {key: (len(values), sum(x > 1 for x, _ in values), max(values))
             for key, values in errors.items()}, {"direct_composites_over_one": composite_errors})


if __name__ == "__main__":
    failed = False
    with ProcessPoolExecutor(max_workers=4) as pool:
        for row in pool.map(check, [(OUTPUT, row) for row in GRID]):
            print(*row, flush=True)
            # Only direct masters are exact references. Official static
            # Inter outlines are reported for comparison, not for fitting.
            _, _, _, kern_error, errors, _ = row
            failed |= bool(kern_error or errors["advance"][2][0] or errors["direct"][2][0])
    raise SystemExit(int(failed))
