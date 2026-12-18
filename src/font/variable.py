"""Local two-axis experiment. Keep all output separate from release inputs."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont
from fontTools.varLib import _add_BASE, _add_HVAR, _add_VVAR, _add_MVAR, _add_gvar, _merge_OTL
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.varLib.models import VariationModel
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import DecomposingRecordingPen

from .build import (DIST, FAMILIES, INTER_VARIABLE, INTER_VARIABLE_EDGE_WEIGHTS,
                    WEIGHTS, _final_ttf_path)

OUT = Path(DIST) / "variable" / "final"
VF = OUT / "GenInterfaceJP-VF.ttf"
GRID = [(family, w, name, Path(_final_ttf_path(family, name)))
        for family in FAMILIES.values() for w, name, _ in WEIGHTS]


def location(family, weight):
    return dict(wght=weight, opsz=family["interOpsz"])


def signature(g):
    if g.isComposite():
        return tuple((c.glyphName, getattr(c, "transform", None)) for c in g.components)
    return getattr(g, "endPtsOfContours", []), getattr(g, "flags", [])


def normalize(font, inter, replacements):
    glyf = font["glyf"]
    glyphs = inter.getGlyphSet() if replacements else None
    for n, source in replacements.items():
        # Decompose only incompatible Latin glyphs to avoid component name
        # collisions between the upstream and merged glyph orders.
        recording = DecomposingRecordingPen(glyphs)
        glyphs[source].draw(recording)
        pen = TTGlyphPen(None)
        recording.replay(pen)
        glyf[n] = pen.glyph()
        glyf[n].recalcBounds(glyf)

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


def grid_model(tags, weights=None):
    # Each non-default peak fades to zero at its two neighbours. This
    # keeps all scalars integral at named instances, including opsz cross
    # terms. Nested supports can accumulate half-unit rounding errors.
    if weights is None:
        weights = [(w - 400) / (300 if w < 400 else 400) for w, _, _ in WEIGHTS]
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


def build(grid=GRID, target=VF, *, direct=False, weight_map=None):
    target.parent.mkdir(parents=True, exist_ok=True)
    masters = [TTFont(path) for *_, path in grid]
    default_weight = 100 if weight_map else 400
    default = next(i for i, (f, w, _, _) in enumerate(grid)
                   if location(f, w) == {"wght": default_weight, "opsz": 14})
    base = masters[default]
    order = base.getGlyphOrder()
    for f in masters:
        if f.getGlyphOrder() != order or f.getBestCmap() != base.getBestCmap():
            raise ValueError("Incompatible glyph order or cmap")
        if direct and f.reader["GSUB"] != base.reader["GSUB"]:
            raise ValueError("Inconsistent substitution tables in direct masters")
    incompatible = []
    tables = [f["glyf"] for f in masters]
    for n in order:
        control = signature(tables[0][n])
        if any(signature(t[n]) != control for t in tables[1:]):
            incompatible.append(n)
    if direct and incompatible:
        raise ValueError(f"Unexpected incompatible VF masters: {incompatible[:20]}")
    replacements = {}
    if incompatible:
        upstream = TTFont(INTER_VARIABLE)
        cmap = upstream.getBestCmap()
        mapped = {n: cmap[c] for c, n in base.getBestCmap().items() if c in cmap}
        for n in incompatible:
            replacements[n] = mapped.get(n, n.removesuffix(".sub").removesuffix(".lat"))
    print("Rebuilding", len(replacements), "glyphs", flush=True)
    for f, (family, w, name, path) in zip(masters, grid):
        print(path.name, flush=True)
        inter = None
        if replacements:
            weight = INTER_VARIABLE_EDGE_WEIGHTS.get(name, {}).get("wght", w)
            instance = instantiateVariableFont(upstream, location(family, weight))
            buf = BytesIO()
            instance.save(buf)
            inter = TTFont(buf)
        normalize(f, inter, replacements)
        del f["GSUB"]  # UI name IDs differ. Reuse Regular's substitution table.
    vf = deepcopy(base)
    if direct:
        family_name = "Gen Interface JP Variable"
        ps_name = "GenInterfaceJPVariable-Thin" if weight_map else "GenInterfaceJPVariable-Regular"
        names = {
            1: family_name,
            3: vf["name"].getDebugName(3).replace(grid[default][-1].stem, ps_name),
            4: family_name,
            6: ps_name,
            16: family_name,
        }
        for record in vf["name"].names:
            if record.nameID in names:
                record.string = names[record.nameID]
    fb = FontBuilder(font=vf)
    fb.setupFvar([("wght", 100, default_weight, 800, "Weight"),
                  ("opsz", 14, 14, 32, "Optical size")],
                 [dict(location=location(f, w), stylename=(
                     ("Display " if f["interOpsz"] == 32 else "") + name))
                  for f, w, name, _ in grid])
    fb.setupStat([dict(tag="wght", name="Weight", values=[
        dict(value=w, name=n, flags=2 if w == 400 else 0) for w, n, _ in WEIGHTS]),
        dict(tag="opsz", name="Optical size", values=[
            dict(value=14, name="Text", flags=2), dict(value=32, name="Display")])])
    tags = ["wght", "opsz"]
    model = grid_model(tags, list(weight_map.values()) if weight_map else None)
    if weight_map:
        from fontTools.ttLib import newTable
        vf["avar"] = newTable("avar")
        vf["avar"].segments = {
            "wght": {-1: -1, **weight_map},
            "opsz": {-1: -1, 0: 0, 1: 1},
        }
    for fn in (_add_BASE, _merge_OTL, _add_MVAR, _add_HVAR, _add_VVAR):
        print(fn.__name__, flush=True)
        fn(vf, model, masters, tags)
    vf["GSUB"] = TTFont(grid[default][-1])["GSUB"]
    print("gvar", flush=True)
    _add_gvar(vf, model, masters, optimize=True, tolerance=0)
    missing = set(order) - vf["gvar"].variations.keys()
    if missing:
        raise ValueError(sorted(missing)[:20])
    vf["head"].flags |= 2
    print("Saving", flush=True)
    vf.save(target)


if __name__ == "__main__":
    build()
