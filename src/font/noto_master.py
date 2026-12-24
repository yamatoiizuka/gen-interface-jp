"""Japanese VF from Noto outlines and the spacing decisions of the direct build."""
from pathlib import Path

import uharfbuzz as hb
from fontTools import subset
from fontTools.misc.fixedTools import floatToFixedToFloat
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.iup import iup_delta, iup_delta_optimize

from .build import (BASELINE_OFFSET, INTER_VARIABLE, NOTO_VARIABLE, SCALE,
                    SUB_EXCLUDE_CODEPOINTS, TARGET_UPM, WEIGHTS, _scale_design_unit)
from .variable import VF, grid_model
from .variable_direct import DIRECT, WORK, direct_grid

MASTER = DIRECT.parent / "master" / "NotoJP-adjusted.ttf"
STORES = ("HVAR", "VVAR", "GDEF", "BASE")
BASELINE = _scale_design_unit(BASELINE_OFFSET)


def noto_positions():
    font = hb.Font(hb.Face(Path(NOTO_VARIABLE).read_bytes()))
    result = {}
    for w, _, source in WEIGHTS:
        font.set_variations({"wght": source})
        result[w] = font.get_var_coords_normalized()[0]
    return result


def weight_map():
    positions = noto_positions()
    k = positions[400]
    return {
        floatToFixedToFloat((w - 400) / (300 if w < 400 else 400), 14):
        floatToFixedToFloat((t - k) / (k if w < 400 else 1 - k), 14)
        for w, t in positions.items()
    }


def calibrate(font):
    """Move the direct grid's serialized peaks and support edges together."""
    mapping = weight_map()
    font["avar"] = newTable("avar")
    font["avar"].segments = {"wght": mapping, "opsz": {-1: -1, 0: 0, 1: 1}}
    for tag in STORES:
        store = font[tag].table.VarStore
        if store:
            for region in store.VarRegionList.Region:
                axis = region.VarRegionAxis[0]
                axis.StartCoord = mapping[axis.StartCoord]
                axis.PeakCoord = mapping[axis.PeakCoord]
                axis.EndCoord = mapping[axis.EndCoord]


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


class NotoSource:
    def __init__(self):
        self.font = TTFont(NOTO_VARIABLE)
        self.scale = TARGET_UPM / self.font["head"].unitsPerEm
        # Both palt and tracking (including glyphSpacing) are reflected in
        # the change in lsb before the merge. No outline fitting is involved.
        original = TTFont(WORK / "Thin" / "Noto.ttf")
        self.shifts = {}
        for family, w, _, path in direct_grid():
            if w != 100:
                continue
            prop = TTFont(WORK / "Thin" / (family["interPrefix"] + "-Noto.ttf"))
            merged = TTFont(path)
            self.shifts[family["interOpsz"]] = (original["hmtx"], prop["hmtx"], merged["hmtx"])

    def geometry(self, name):
        base = name.removesuffix(".ss09")
        prop_name = base.removesuffix(".orig")
        source = "uni2027" if prop_name == "uni30FB" else prop_name
        shifts = {}
        for size, (original, prop, merged) in self.shifts.items():
            placement = prop[prop_name][1] - original[source][1]
            # ss09 is installed after scaling, in final font units.
            shifts[size] = SCALE * placement + merged[name][1] - merged[base][1]
        g = self.font["glyf"][source]
        variations = self.font["gvar"].variations[source]
        if variations:
            variation, = variations
            coords = list(g.coordinates) + [(0, 0)] * 4
            delta = iup_delta(variation.coordinates, coords, g.endPtsOfContours)[:-4]
        else:
            delta = [(0, 0)] * len(g.coordinates)
        return g.coordinates, delta, shifts


def adjusted_points(points, delta, shifts, scale, t, size):
    shift = round(shifts[size] - shifts[14])
    return [(round(scale * (x + t * dx) + shifts[14]) + shift,
             round(scale * (y + t * dy) + BASELINE))
            for (x, y), (dx, dy) in zip(points, delta, strict=True)]


def build():
    font = TTFont(DIRECT / VF.name)
    del font["gvar"]
    calibrate(font)
    names = set(font.getGlyphOrder()) - latin_names(font)
    sub = subset.Subsetter(options=subset.Options(
        glyph_names=True, notdef_outline=True, layout_features=["*"], layout_closure=False,
        name_IDs=["*"], name_languages=["*"], drop_tables=["DSIG"],
    ))
    sub.populate(glyphs=names)
    sub.subset(font)
    assert set(font.getGlyphOrder()) == names
    print("Japanese glyphs", len(names), flush=True)
    source = NotoSource()
    positions = noto_positions()
    # Three bases per optical size: Regular is evaluated on the same line
    # before rounding. Display translates every point by the same integer.
    model = grid_model(["wght", "opsz"], [-1, 0, 1])
    metrics = grid_model(["wght", "opsz"], list(weight_map().values()))
    grid = [(family["interOpsz"], w, TTFont(path)) for family, w, _, path in direct_grid()]
    outlines = [row for row in grid if row[1] in (100, 400, 800)]
    a = SCALE * source.scale
    font["gvar"] = newTable("gvar")
    variations = font["gvar"].variations
    for name in font.getGlyphOrder():
        glyph = font["glyf"][name]
        instances = []
        if glyph.numberOfContours:
            points, delta, shifts = source.geometry(name)
            assert len(points) == len(glyph.coordinates), name
        # Widths follow all eight HVAR knots. Vertical origins follow the
        # outline model, omitting intermediate direct rounding noise.
        width_deltas = metrics.getDeltas([m["hmtx"][name][0] for _, _, m in grid])
        for size, w, master in outlines:
            coords = []
            if glyph.numberOfContours:
                coords = adjusted_points(points, delta, shifts, a, positions[w], size)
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
