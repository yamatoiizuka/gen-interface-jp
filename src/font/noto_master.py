"""Japanese VF from Noto outlines and the spacing decisions of the direct build."""
from fontTools import subset
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.iup import iup_delta_optimize

from .build import INTER_VARIABLE, SUB_EXCLUDE_CODEPOINTS
from .variable import VF, grid_model, noto_positions
from .variable_direct import DIRECT, direct_grid

MASTER = DIRECT.parent / "master" / "NotoJP-adjusted.ttf"
STORES = ("HVAR", "VVAR", "GDEF", "BASE")


def inter_names(it, byname, cmap):
    excluded = set()
    for item in SUB_EXCLUDE_CODEPOINTS:
        edges = [int(value.removeprefix("U+"), 16) for value in item.split("-")]
        excluded.update(range(edges[0], edges[-1] + 1))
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


def build():
    font = TTFont(DIRECT / VF.name)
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
    positions = noto_positions()
    # Both vertical phantoms follow the single Thin-to-Black outline line.
    model = grid_model(["wght", "opsz"], [0, 1])
    metrics = grid_model(["wght", "opsz"], list(positions.values()))
    grid = [(family["interOpsz"], w, TTFont(path)) for family, w, _, path in direct_grid()]
    outlines = [row for row in grid if row[1] in (100, 800)]
    font["gvar"] = newTable("gvar")
    variations = font["gvar"].variations
    for name in font.getGlyphOrder():
        glyph = font["glyf"][name]
        instances = []
        # Widths follow all eight HVAR knots. Vertical origins follow the
        # outline model, omitting intermediate direct rounding noise.
        width_deltas = metrics.getDeltas([m["hmtx"][name][0] for _, _, m in grid])
        # Direct endpoints already went through build._write_noto_geometry
        # and the same alternate installation as the static faces.
        for _, _, master in outlines:
            coords = list(getattr(master["glyf"][name], "coordinates", ()))
            height, tsb = master["vmtx"][name]
            top = getattr(master["glyf"][name], "yMax", 0) + tsb
            instances.append(GlyphCoordinates(coords + [
                (0, 0), (width_deltas[0], 0), (0, top), (0, top - height)]))
        base, *deltas = model.getDeltas(instances)
        font["glyf"]._setCoordinates(name, base.copy(), font["hmtx"].metrics, font["vmtx"].metrics)
        variations[name] = []
        for support, d in zip(model.supports[1:], deltas, strict=True):
            if set(support) == {"opsz"}:
                d[-3] = (width_deltas[metrics.supports.index(support)], 0)
            if any(d.array):
                opt = iup_delta_optimize(d, base, getattr(glyph, "endPtsOfContours", []), tolerance=0)
                variations[name].append(TupleVariation(support, opt))
        for support, dw in zip(metrics.supports, width_deltas, strict=True):
            if dw and "wght" in support:
                coords = [None] * len(base)
                coords[-3] = (dw, 0)
                variations[name].append(TupleVariation(support, coords))
    MASTER.parent.mkdir(parents=True, exist_ok=True)
    font.save(MASTER)
    print(MASTER, flush=True)


if __name__ == "__main__":
    build()
