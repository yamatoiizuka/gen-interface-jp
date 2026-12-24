"""Build the two-axis Inter 4.1 prototype from the 2048-A-exact profile."""

from copy import deepcopy
from io import BytesIO
from pathlib import Path

import uharfbuzz as hb
from fontTools.misc.fixedTools import floatToFixedToFloat
from fontTools.ttLib import TTFont
from fontTools.ttLib.reorderGlyphs import _REORDER_RULES, _bfs_base_table
from fontTools.ttLib.tables._f_v_a_r import Axis
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.unicodedata import script
from fontTools.varLib import varStore
from fontTools.varLib.builder import buildVarRegionAxis
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.varLib.iup import iup_delta, iup_delta_optimize
from fontTools.varLib.models import piecewiseLinearMap

from .build import INTER_VARIABLE, SUB_EXCLUDE_CODEPOINTS
from .variable import GRID
from .variable_delivery import OUT, ROOT, VF, encode
from .variable_direct import master_path

OUTPUT = ROOT / "inter-2048" / VF.name
STORES = ("HVAR", "VVAR", "GDEF", "BASE")
# Interpolated Regular outlines this far from the static Regular, in font
# units, get the Regular master as their default instead.
REGULAR_LIMIT = 6
REGULAR_GRID = 4


def inter_weight(w):
    return w + 0.25 * max(0, 200 - w) - 0.25 * max(0, w - 700)


def inter_position():
    """Inter's normalized weight for a Gen weight, and its two endpoint values."""
    h = hb.Font(hb.Face(Path(INTER_VARIABLE).read_bytes()))

    def raw(w):
        h.set_variations({"wght": inter_weight(w)})
        return h.get_var_coords_normalized()[1]

    low, high = -raw(100), raw(800)

    def position(w):
        # Inter is limited to 125..775, so Gen 100 and 800 sit at -1 and 1.
        v = raw(w)
        return floatToFixedToFloat(v / (high if v > 0 else low), 14)

    return position, low, high


def weight_map():
    """Gen 100..800 to the limited Inter axis, sampled at every integer weight."""
    position, *_ = inter_position()
    points = [((w - 400) / (300 if w < 400 else 400), position(w))
              for w in range(100, 801)]
    keep = [0]
    for j in range(2, len(points)):
        (x0, y0), (x1, y1) = points[keep[-1]], points[j]
        # Drop knots that the neighbouring segment already reproduces. The
        # samples carry F2Dot14 rounding from both Inter and the rescaling.
        if points[j - 1][0] == 0 or any(
            abs(y0 + (y1 - y0) * (x - x0) / (x1 - x0) - y) > 1.5 / 16384
            for x, y in points[keep[-1] + 1:j]
        ):
            keep.append(j - 1)
    keep.append(len(points) - 1)
    return {floatToFixedToFloat(points[i][0], 14): points[i][1] for i in keep}


def quantize(f):
    """Round Japanese bases/deltas, repairing inferred points at the bold end."""
    a, b, limit = 4, 6, 4
    gly = f["glyf"]
    metrics = f["hmtx"].metrics

    exclude = {
        n
        for cp, n in f.getBestCmap().items()
        if cp < 256 or script(chr(cp)) == "Latn" or 0x3000 <= cp < 0x3100
    }

    def quant(x, s):
        return round(x / s) * s

    for n, vs in f["gvar"].variations.items():
        g = gly[n]
        if (
            n in exclude
            or len(vs) != 2
            or g.numberOfContours <= 0
            or vs[1].axes != {"wght": (0, 1, 1)}
        ):
            continue

        v = vs[1]
        co = list(g.coordinates) + [(0, 0)] * 4
        old = iup_delta(v.coordinates, co, g.endPtsOfContours)
        xy = [(quant(x, a), quant(y, a)) for x, y in co]
        dd = [
            None if q is None else (quant(q[0], b), quant(q[1], b))
            for q in v.coordinates[:-4]
        ] + v.coordinates[-4:]
        for k in range(5):
            new = iup_delta(dd, xy, g.endPtsOfContours)
            bad = 0
            for j in range(len(co) - 4):
                dx = co[j][0] - xy[j][0] + old[j][0]
                dy = co[j][1] - xy[j][1] + old[j][1]
                if abs(new[j][0] - dx) > limit or abs(new[j][1] - dy) > limit:
                    dd[j] = (quant(dx, b), quant(dy, b))
                    bad += 1
            if not bad:
                break
        if bad:
            continue
        g.coordinates = GlyphCoordinates(xy[:-4])
        prev = g.xMin
        g.recalcBounds(gly)
        w, l = metrics[n]
        metrics[n] = (w, l + g.xMin - prev)
        v.coordinates = dd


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


def append_store(target, source):
    """Prepend the inactive Japanese axis to a store in Inter axis order."""
    regions = target.VarRegionList
    offset = len(regions.Region)
    index = len(target.VarData)
    for region in source.VarRegionList.Region:
        region.VarRegionAxis.insert(0, buildVarRegionAxis((0.0, 0.0, 0.0)))
        regions.Region.append(region)
    regions.RegionCount = len(regions.Region)
    for data in source.VarData:
        data.VarRegionIndex = [v + offset for v in data.VarRegionIndex]
        target.VarData.append(data)
    target.VarDataCount = len(target.VarData)
    return index


def attach_inter(f):
    """Isolate Inter weight on a temporary axis while rebasing Japanese masters."""
    x = "INTW"
    it = TTFont(INTER_VARIABLE)
    if [a.axisTag for a in it["fvar"].axes] != ["opsz", "wght"]:
        raise ValueError("Expected Inter 4.1 with opsz, wght")
    g = f["glyf"]
    gv = f["gvar"].variations
    # Resolve lazy data before extending the axis list
    for k in [*STORES, "avar", "fvar", "STAT"]:
        f[k]
    for n in f.getGlyphOrder():
        gv[n]
    a = Axis()
    a.axisTag = x
    a.axisNameID = f["name"].addName("Inter Weight")
    a.minValue = 100
    a.defaultValue = 400
    a.maxValue = 900
    a.flags = 1
    f["fvar"].axes.append(a)
    for inst in f["fvar"].instances:
        inst.coordinates[x] = inter_weight(inst.coordinates["wght"])
    for tag in STORES:
        store = f[tag].table.VarStore
        if store:
            rl = store.VarRegionList
            for r in rl.Region:
                r.VarRegionAxis.append(buildVarRegionAxis((0.0, 0.0, 0.0)))
            rl.RegionAxisCount = 3
    f["avar"].segments[x] = it["avar"].segments["wght"]
    # Inter HVAR in its original axis order opsz, wght
    hv = f["HVAR"].table
    ih = it["HVAR"].table
    idx = append_store(hv.VarStore, ih.VarStore)
    # The profile strips names. The direct master retains names in the same GID order.
    ref = TTFont(master_path(GRID[3][-1]))
    byname = dict(zip(ref.getGlyphOrder(), f.getGlyphOrder(), strict=True))
    cmap = f.getBestCmap()

    names = inter_names(it, byname, cmap)

    def copy(n):
        target = names[n]
        gg = deepcopy(it["glyf"][n])
        if gg.isComposite():
            for c in gg.components:
                c.glyphName = names[c.glyphName]
        g[target] = gg
        f["hmtx"][target] = it["hmtx"][n]
        hv.AdvWidthMap.mapping[target] = ih.AdvWidthMap.mapping[n] + (idx << 16)
        gv[target] = [
            TupleVariation(
                {(x if k == "wght" else k): v for k, v in t.axes.items()}, t.coordinates
            )
            for t in it["gvar"].variations[n]
        ]

    for n in names:
        copy(n)

    source = TTFont(INTER_VARIABLE)
    source.setGlyphOrder([names.get(n, n) for n in source.getGlyphOrder()])
    k = source["GPOS"].table
    old = f["GPOS"].table
    targetStore = f["GDEF"].table.VarStore
    sourceStore = source["GDEF"].table.VarStore
    f["GDEF"].table.MarkGlyphSetsDef = source["GDEF"].table.MarkGlyphSetsDef
    idx = append_store(targetStore, sourceStore)

    class Remap:
        def __getitem__(self, i):
            return i + (idx << 16) if i != 0xFFFFFFFF else i

    varStore.Object_remap_device_varidxes(k, Remap())
    # The direct build puts the ten Inter lookups after five Japanese lookups.
    if len(k.LookupList.Lookup) != 10 or len(old.LookupList.Lookup) < 15:
        raise ValueError("Unexpected GPOS lookup layout")
    for j in range(10):
        old.LookupList.Lookup[5 + j] = k.LookupList.Lookup[j]
    for tag in ["GDEF", "GPOS"]:
        for path in _bfs_base_table(f[tag].table, tag):
            val = path[-1].value
            for rule in _REORDER_RULES.get(
                (type(val), getattr(val, "Format", None)), []
            ):
                rule.apply(f, val)

    f["post"].formatType = 2.0
    f["post"].extraNames = []
    f["post"].mapping = {}
    return set(names.values())


def rebase(f, latin):
    """Limit Inter to 125..775 so both scripts share the 100 and 800 endpoints."""
    position, low, high = inter_position()
    original = {n: f["gvar"].variations[n] for n in latin}
    # Scale Inter's two weight spans by hand to keep their original IUP masks.
    scale = {None: 1, (-1, -1, 0): low, (0, 1, 1): high}
    for vs in original.values():
        for v in vs:
            v.scaleDeltas(scale[v.axes.get("INTW")])
            v.roundDeltas()
    for n in latin:
        f["gvar"].variations[n] = []
    g = f["gvar"].variations
    jp = {}
    for n, vs in g.items():
        if any(t.axes.get("wght") == (0, 1, 1) for t in vs):
            jp[n] = vs
            g[n] = []
    old = list(f["avar"].segments["wght"].values())[1:]
    instantiateVariableFont(
        f, {"wght": (100, 400, 800), "INTW": (125, 400, 775)},
        inplace=True, optimize=False,
    )

    g = f["gvar"].variations
    g.update(original)
    f["fvar"].axes.pop()
    for i in f["fvar"].instances:
        i.coordinates.pop("INTW")
    av = f["avar"].segments
    av.pop("INTW")
    knots = list(av["wght"].values())
    pts = [position(w) for w in range(100, 801, 100)]

    av["wght"] = weight_map()

    mapping = dict(zip(knots, pts, strict=True))

    def remap(x):
        # Snap instancer rounding noise at the eight measured peaks.
        nearest = min(knots, key=lambda t: abs(t - x))
        return piecewiseLinearMap(nearest if abs(nearest - x) < 0.0001 else x, mapping)

    for key in STORES:
        rl = f[key].table.VarStore.VarRegionList
        for r in rl.Region:
            inter_axis = r.VarRegionAxis.pop()
            jp_axis = r.VarRegionAxis[0]
            if inter_axis.PeakCoord:
                if jp_axis.PeakCoord:
                    raise ValueError("Mixed-axis region cannot be collapsed")
                r.VarRegionAxis[0] = inter_axis
            else:
                support = (jp_axis.StartCoord, jp_axis.PeakCoord, jp_axis.EndCoord)
                r.VarRegionAxis[0] = buildVarRegionAxis(tuple(map(remap, support)))
        rl.RegionAxisCount = 2
    for n, vs in g.items():
        for v in vs:
            if "INTW" in v.axes:
                v.axes["wght"] = v.axes.pop("INTW")
            elif "wght" in v.axes:
                v.axes["wght"] = tuple(map(remap, v.axes["wght"]))
    return jp, pts, old


def endpoints(f, jp, pts, old):
    """Recenter the single-span glyphs and keep a sparse tuple on each side."""
    gly = f["glyf"]
    hm = f["hmtx"].metrics
    vm = f["vmtx"].metrics
    for n, vs in jp.items():
        v = next(t for t in vs if "wght" in t.axes)
        mask = v.coordinates.copy()
        co, ctrl = gly._getCoordinatesAndControls(n, hm, vm)
        v.calcInferredDeltas(co, ctrl.endPts)
        d = GlyphCoordinates(v.coordinates)
        mid = d * old[3]
        mid.toInt()
        new = co + mid
        gly._setCoordinates(n, new.copy(), hm, vm)
        out = [t for t in vs if t is not v]
        glyph = gly[n]
        for j in [0, 7] if glyph.numberOfContours > 0 else [0, 1, 2, 4, 5, 6, 7]:
            r = d * old[j]
            r.toInt()
            r -= mid
            axis = (pts[max(0, j - 1)], pts[j], pts[min(7, j + 1)])
            coords = list(r)
            if glyph.numberOfContours > 0:
                # Both peaks are axis endpoints, so the fvar range clamps
                # Japanese and Latin weights together.
                axis = (0, 1, 1) if j == 7 else (-1, -1, 0)
                sparse = [
                    None if v is None else z for v, z in zip(mask, coords, strict=True)
                ]
                for _ in range(5):
                    inferred = iup_delta(
                        sparse,
                        list(glyph.coordinates) + [(0, 0)] * 4,
                        glyph.endPtsOfContours,
                    )
                    bad = [
                        i
                        for i, (x, y) in enumerate(inferred)
                        if abs(x - coords[i][0]) > 2 or abs(y - coords[i][1]) > 2
                    ]
                    if not bad:
                        coords = sparse
                        break
                    for i in bad:
                        sparse[i] = coords[i]
            out.append(TupleVariation({"wght": axis}, coords))
        f["gvar"].variations[n] = out


def regular_path():
    return master_path(
        next(p for fam, w, _, p in GRID if w == 400 and fam["interOpsz"] == 14)
    )


def regular_error(base, ref):
    """Largest coordinate difference once both left side bearings line up."""
    shift = base[-4][0] - ref[-4][0]
    return shift, max(
        max(abs(x - u - shift), abs(y - v))
        for (x, y), (u, v) in zip(base[:-4], ref[:-4], strict=True)
    )


def regular_masters(f, jp):
    """Store Regular for the glyphs whose interpolated Regular drifts furthest.

    Thin and ExtraBold stay where the two-master interpolation put them. Only
    the default outline moves, so the two weight tuples stop being proportional
    and need more explicit points. That cost is why this is selective.
    """
    ref = TTFont(regular_path())
    names = dict(zip(f.getGlyphOrder(), ref.getGlyphOrder(), strict=True))
    gly = f["glyf"]
    hm = f["hmtx"].metrics
    vm = f["vmtx"].metrics
    rm = ref["hmtx"].metrics
    rv = ref["vmtx"].metrics
    replaced = []
    for n in jp:
        if gly[n].numberOfContours <= 0:
            continue
        vs = f["gvar"].variations[n]
        spans = [t for t in vs if "wght" in t.axes]
        if sorted(tuple(t.axes.items()) for t in spans) != [
            (("wght", (-1, -1, 0)),), (("wght", (0, 1, 1)),)
        ]:
            raise ValueError(f"{n}: expected one weight tuple on each side")
        base, ctrl = gly._getCoordinatesAndControls(n, hm, vm)
        target, _ = ref["glyf"]._getCoordinatesAndControls(names[n], rm, rv)
        shift, error = regular_error(base, target)
        if error < REGULAR_LIMIT:
            continue
        new = [
            (
                round((x + shift) / REGULAR_GRID) * REGULAR_GRID,
                round(y / REGULAR_GRID) * REGULAR_GRID,
            )
            for x, y in target[:-4]
        ] + list(base[-4:])
        out = [t for t in vs if "wght" not in t.axes]
        for t in spans:
            full = iup_delta(t.coordinates, base, ctrl.endPts)
            delta = [
                (round(x + dx - u), round(y + dy - v))
                for (x, y), (dx, dy), (u, v) in zip(base, full, new, strict=True)
            ]
            out.append(
                TupleVariation(
                    dict(t.axes),
                    iup_delta_optimize(delta, new, ctrl.endPts, tolerance=2),
                )
            )
        gly._setCoordinates(n, GlyphCoordinates(new), hm, vm)
        f["gvar"].variations[n] = out
        replaced.append(n)
    return replaced


def rename(f):
    n = f["name"]
    thin = n.addName("Thin")
    for inst in f["fvar"].instances:
        if inst.subfamilyNameID == 17:
            inst.subfamilyNameID = thin
    for record in n.names:
        if record.nameID == 17:
            record.string = "Regular"
    for v in f["STAT"].table.AxisValueArray.AxisValue:
        if v.ValueNameID == 17:
            v.ValueNameID = thin


def roundtrip(font):
    # The next stage reads the same integer coordinates as a TTF consumer.
    stream = BytesIO()
    font.save(stream)
    return TTFont(stream)


def build():
    f = TTFont(OUT / VF.name)
    quantize(f)
    f = roundtrip(f)
    latin = attach_inter(f)
    f = roundtrip(f)
    jp, pts, old = rebase(f, latin)
    endpoints(f, jp, pts, old)
    print(f"Regular masters: {len(regular_masters(f, jp))}", flush=True)
    rename(f)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    f.save(OUTPUT)
    print(OUTPUT, flush=True)
    encode(OUTPUT)


if __name__ == "__main__":
    build()
