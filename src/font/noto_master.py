"""Japanese VF from Noto outlines and the spacing decisions of the direct build."""
from fontTools import subset
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.iup import iup_delta_optimize
from merge_fonts import parse_codepoint_list

from .build import INTER_VARIABLE, SUB_EXCLUDE_CODEPOINTS
from .variable import DIRECT_VF as SOURCE, MASTER, grid_model, noto_positions
from .variable_direct import direct_grid
from .variation_tables import horizontal_phantoms

STORES = ("HVAR", "VVAR", "GDEF", "BASE")


def inter_names(it, byname, cmap):
    excluded = parse_codepoint_list(SUB_EXCLUDE_CODEPOINTS)
    names = {
        n: byname.get(n + ".lat", byname[n])
        for n in it.getGlyphOrder()
        if n in byname and n != ".notdef"
    }
    for cp, n in it.getBestCmap().items():
        if cp in cmap and cp not in excluded:
            names[n] = cmap[cp]
    if len(set(names.values())) != len(it.getGlyphOrder()) - 1:
        raise ValueError(
            "Expected a unique destination for every Inter glyph except .notdef"
        )
    if {cmap[c] for c in excluded if c in cmap}.intersection(names.values()):
        raise ValueError("Inter glyph overlaps a reserved Japanese glyph")
    return names


def latin_names(font):
    order = font.getGlyphOrder()
    names = inter_names(TTFont(INTER_VARIABLE), dict(zip(order, order)), font.getBestCmap())
    # The merged U+2027 is Inter's composite, including its ss09 copy.
    return set(names.values()) | {"uni2027.ss09"}


def _subset_japanese(font):
    del font["gvar"]
    names = set(font.getGlyphOrder()) - latin_names(font)
    sub = subset.Subsetter(options=subset.Options(
        glyph_names=True, notdef_outline=True, layout_features=["*"], layout_closure=False,
        name_IDs=["*"], name_languages=["*"], drop_tables=["DSIG"],
    ))
    sub.populate(glyphs=names)
    sub.subset(font)
    assert set(font.getGlyphOrder()) == names
    print("Japanese glyphs", len(names), flush=True)


def _build_glyph_variations(font, name, masters, outlines, model, metrics):
    glyph = font["glyf"][name]
    instances = []
    # Widths follow all eight HVAR knots. Vertical origins follow the
    # outline model, omitting intermediate direct rounding noise.
    width_deltas = metrics.getDeltas([m["hmtx"][name][0] for m in masters])
    # Direct endpoints already went through build._write_noto_geometry
    # and the same alternate installation as the static faces.
    for master in outlines:
        coords = list(getattr(master["glyf"][name], "coordinates", ()))
        height, tsb = master["vmtx"][name]
        top = getattr(master["glyf"][name], "yMax", 0) + tsb
        instances.append(GlyphCoordinates(coords + [
            (0, 0), (width_deltas[0], 0), (0, top), (0, top - height)]))
    base, *deltas = model.getDeltas(instances)
    font["glyf"]._setCoordinates(name, base.copy(), font["hmtx"].metrics, font["vmtx"].metrics)
    tuples = font["gvar"].variations[name] = []
    for support, d in zip(model.supports[1:], deltas, strict=True):
        if set(support) == {"opsz"}:
            d[-3] = (width_deltas[metrics.supports.index(support)], 0)
        if any(d.array):
            opt = iup_delta_optimize(d, base, getattr(glyph, "endPtsOfContours", []), tolerance=0)
            tuples.append(TupleVariation(support, opt))
    for support, dw in zip(metrics.supports, width_deltas, strict=True):
        if dw and "wght" in support:
            tuples.append(horizontal_phantoms(support, base, None, dw))


def build():
    font = TTFont(SOURCE)
    _subset_japanese(font)
    positions = noto_positions()
    # Both vertical phantoms follow the single Thin-to-Black outline line.
    model = grid_model(["wght", "opsz"], [0, 1])
    metrics = grid_model(["wght", "opsz"], list(positions.values()))
    grid = direct_grid()
    masters = [TTFont(row.path) for row in grid]
    outlines = [m for row, m in zip(grid, masters, strict=True) if row.weight in (100, 800)]
    font["gvar"] = newTable("gvar")
    for name in font.getGlyphOrder():
        _build_glyph_variations(font, name, masters, outlines, model, metrics)
    MASTER.parent.mkdir(parents=True, exist_ok=True)
    font.save(MASTER)
    print(MASTER, flush=True)


if __name__ == "__main__":
    build()
