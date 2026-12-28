"""Compile the compatible direct masters and define the shared variation model."""
from copy import deepcopy
from pathlib import Path
from typing import NamedTuple

import uharfbuzz as hb
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont, newTable
from fontTools.varLib import _add_BASE, _add_HVAR, _add_VVAR, _add_MVAR, _add_gvar, _merge_OTL
from fontTools.varLib.models import VariationModel

from .build import NOTO_VARIABLE, DIST, FAMILIES, WEIGHTS, _final_ttf_path

ROOT = Path(DIST) / "variable"
DIRECT = ROOT / "direct"
WORK = DIRECT / "work"
MASTERS = DIRECT / "masters"
VF = ROOT / "two-axis" / "GenInterfaceJP-VF.ttf"
DIRECT_VF = DIRECT / VF.name
MASTER = ROOT / "master" / "NotoJP-adjusted.ttf"
YAKU_VF = ROOT / "yaku" / VF.name
MICRO_VF = ROOT / "micro" / VF.name
MICRO_WEBFONT = MICRO_VF.parent / "webfont"


class GridRow(NamedTuple):
    family: dict
    weight: int
    name: str
    path: Path


GRID = [GridRow(family, w, name, Path(_final_ttf_path(family, name)))
        for family in FAMILIES.values() for w, name, _ in WEIGHTS]


def location(family, weight):
    return dict(wght=weight, opsz=family["interOpsz"])


def signature(g):
    if g.isComposite():
        return tuple((c.glyphName, getattr(c, "transform", None)) for c in g.components)
    return getattr(g, "endPtsOfContours", []), getattr(g, "flags", [])


def normalize(font):
    glyf = font["glyf"]
    # TrueType variable fonts require xMin == lsb. Preserve the position
    # of each component when its own local origin moves.
    shifts = {n: lsb - getattr(glyf[n], "xMin", 0)
              for n, (_, lsb) in font["hmtx"].metrics.items()}
    for n, dx in shifts.items():
        g = glyf[n]
        if g.isComposite():
            for c in g.components:
                shift = shifts[c.glyphName]
                if shift and hasattr(c, "transform"):
                    raise ValueError(n)
                c.x += dx - shift
        elif dx and g.numberOfContours:
            g.coordinates.translate((dx, 0))
        if dx and g.numberOfContours:
            g.xMin += dx
            g.xMax += dx


def noto_positions():
    font = hb.Font(hb.Face(Path(NOTO_VARIABLE).read_bytes()))
    result = {}
    for w, _, source in WEIGHTS:
        font.set_variations({"wght": source})
        result[w] = font.get_var_coords_normalized()[0]
    return result


def weight_map(font):
    # Ask HarfBuzz for the input to avar using just the serialized fvar.
    # At 700 this differs from rounding (700 - 100) / 700 directly.
    raw = font["fvar"].compile(font)
    face = hb.Face.create_for_tables(lambda _, tag, data: raw if tag == "fvar" else b"", None)
    plain = hb.Font(face)
    mapping = {-1: -1}
    for w, peak in noto_positions().items():
        plain.set_variations({"wght": w})
        mapping[plain.get_var_coords_normalized()[0]] = peak
    return mapping


def grid_model(tags, weights=None):
    # Each non-default peak fades to zero at its two neighbours. This
    # keeps all scalars integral at named instances, including opsz cross
    # terms. Nested supports can accumulate half-unit rounding errors.
    if weights is None:
        weights = list(noto_positions().values())
    model = VariationModel([dict(wght=w, opsz=o) for o in (0, 1)
                            for w in weights], axisOrder=tags)
    for region in model.supports:
        if "wght" in region:
            peak = region["wght"][1]
            i = weights.index(peak)
            region["wght"] = (weights[max(0, i-1)], peak,
                              weights[min(len(weights)-1, i+1)])
    model._computeDeltaWeights()
    return model


def _setup_axes_and_instances(vf, grid, default):
    fb = FontBuilder(font=vf)
    fb.setupFvar([("wght", 100, 100, 800, "Weight"),
                  ("opsz", 14, 14, 32, "Optical size")],
                 [dict(location=location(row.family, row.weight), stylename=(
                     ("Display " if row.family["interOpsz"] == 32 else "") + row.name))
                  for row in grid])
    fb.setupStat([dict(tag="wght", name="Weight", values=[
        dict(value=w, name=n, flags=2 if w == 400 else 0) for w, n, _ in WEIGHTS]),
        dict(tag="opsz", name="Optical size", values=[
            dict(value=14, name="Text", flags=2), dict(value=32, name="Display")])])
    # FontBuilder reuses legacy name ID 2 for Regular. In fvar only the
    # default instance (Thin) should use subfamily name IDs 2 or 17.
    for i, instance in enumerate(vf["fvar"].instances):
        if i != default and instance.subfamilyNameID in (2, 17):
            label = vf["name"].getDebugName(instance.subfamilyNameID)
            instance.subfamilyNameID = vf["name"].addName(label, platforms=[(3, 1, 0x409)])
    for axis, japanese in zip(vf["fvar"].axes, ("太さ", "オプティカルサイズ")):
        vf["name"].setName(japanese, axis.axisNameID, 3, 1, 0x411)


def _validate_masters(masters, base):
    order = base.getGlyphOrder()
    for f in masters:
        if f.getGlyphOrder() != order or f.getBestCmap() != base.getBestCmap():
            raise ValueError("Incompatible glyph order or cmap")
        if f.reader["GSUB"] != base.reader["GSUB"]:
            raise ValueError("Inconsistent substitution tables in direct masters")
    incompatible = []
    tables = [f["glyf"] for f in masters]
    for n in order:
        control = signature(tables[0][n])
        if any(signature(t[n]) != control for t in tables[1:]):
            incompatible.append(n)
    if incompatible:
        raise ValueError(f"Unexpected incompatible VF masters: {incompatible[:20]}")
    return order


def _set_names(vf, row):
    family_name = "Gen Interface JP Variable"
    style = row.name
    ps_name = f"GenInterfaceJPVariable-{style}"
    names = {
        1: f"{family_name} {style}",
        3: vf["name"].getDebugName(3).replace(row.path.stem, ps_name),
        4: f"{family_name} {style}",
        6: ps_name,
        16: family_name,
    }
    for record in vf["name"].names:
        if record.nameID in names:
            record.string = names[record.nameID]
    # Variations PostScript name prefix, as in Noto Sans JP Variable.
    vf["name"].setName("GenInterfaceJPVariable", 25, 3, 1, 0x409)


def _add_variation_tables(vf, masters, base_path, order):
    tags = ["wght", "opsz"]
    vf["avar"] = newTable("avar")
    vf["avar"].segments = {"wght": weight_map(vf), "opsz": {-1: -1, 0: 0, 1: 1}}
    model = grid_model(tags)
    for fn in (_add_BASE, _merge_OTL, _add_MVAR, _add_HVAR, _add_VVAR):
        print(fn.__name__, flush=True)
        fn(vf, model, masters, tags)
    vf["GSUB"] = TTFont(base_path)["GSUB"]
    print("gvar", flush=True)
    _add_gvar(vf, model, masters, optimize=True, tolerance=0)
    missing = set(order) - vf["gvar"].variations.keys()
    if missing:
        raise ValueError(sorted(missing)[:20])


def build(grid, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    masters = [TTFont(row.path) for row in grid]
    default = next(i for i, row in enumerate(grid)
                   if location(row.family, row.weight) == {"wght": 100, "opsz": 14})
    base = masters[default]
    order = _validate_masters(masters, base)
    for f in masters:
        normalize(f)
        del f["GSUB"]
    vf = deepcopy(base)
    _set_names(vf, grid[default])
    _setup_axes_and_instances(vf, grid, default)
    _add_variation_tables(vf, masters, grid[default].path, order)
    vf["head"].flags |= 2
    print("Saving", flush=True)
    vf.save(target)


def encode(path):
    with TTFont(path) as font:
        font.flavor = "woff2"
        woff = path.with_suffix(".woff2")
        font.save(woff)
    print(path.name, path.stat().st_size, woff.name, woff.stat().st_size, flush=True)


def save_and_encode(font, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    font.save(path)
    encode(path)
