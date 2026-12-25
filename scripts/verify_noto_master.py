"""Check serialized Japanese outlines (raw points) and HarfBuzz advances."""
import argparse
from array import array
from collections import Counter
from math import ceil
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.varLib.iup import iup_delta
from fontTools.varLib.models import supportScalar

from font.build import DIST_TTF, SCALE, NOTO_VARIABLE, TARGET_UPM, BASELINE_OFFSET, _scale_design_unit
from font.noto_master import MASTER
from font.variable_direct import WORK, direct_grid
from font.variable import GRID, noto_positions, signature

if __package__:
    from .verify_static_rounding import reference_shifts, vendor_palt
else:
    from verify_static_rounding import reference_shifts, vendor_palt


BASELINE_DIR = Path(DIST_TTF).parents[1] / "dist-baseline/ttf-0.8.1"


BASELINE = _scale_design_unit(BASELINE_OFFSET)


# Independent reference from raw vendor gvar and fractional vendor placement.
class NotoSource:
    def __init__(self):
        self.font = TTFont(NOTO_VARIABLE)
        self.scale = TARGET_UPM / self.font["head"].unitsPerEm
        palt = vendor_palt(self.font)
        self.shifts = {}
        for family, w, _, path in direct_grid():
            if w != 100:
                continue
            prop = TTFont(WORK / "Thin" / (family["interPrefix"] + "-Noto.ttf"))
            merged = TTFont(path)
            self.shifts[family["interOpsz"]] = (
                reference_shifts(self.font, prop, family, palt), merged["hmtx"])

    def geometry(self, name):
        base = name.removesuffix(".ss09")
        prop_name = base.removesuffix(".orig")
        source = "uni2027" if prop_name == "uni30FB" else prop_name
        shifts = {}
        for size, (placement, merged) in self.shifts.items():
            # ss09 is installed after scaling, in final font units.
            shifts[size] = SCALE * placement[prop_name] + merged[name][1] - merged[base][1]
        g = self.font["glyf"][source]
        variations = self.font["gvar"].variations[source]
        if variations:
            variation, = variations
            coords = list(g.coordinates) + [(0, 0)] * 4
            delta = iup_delta(variation.coordinates, coords, g.endPtsOfContours)[:-4]
        else:
            delta = [(0, 0)] * len(g.coordinates)
        return g.coordinates, delta, shifts


def check(args, names=None, root=BASELINE_DIR):
    path, size, weights = args
    font = TTFont(path)
    hbfont = hb.Font(hb.Face(path.read_bytes()))
    source = NotoSource()
    positions = noto_positions()
    if names is None:
        names = TTFont(MASTER).getGlyphOrder()
    refs = {w: TTFont(root / p.relative_to(DIST_TTF)) for family, w, _, p in GRID
            if family["interOpsz"] == size and w in weights}
    exports = {w: TTFont(p) for f, w, _, p in GRID if f["interOpsz"] == size and w in weights}
    locations = {}
    results = {}
    for w, ref in refs.items():
        loc = {"wght": w, "opsz": size}
        hbfont.set_variations(loc)
        locations[w] = dict(zip(("wght", "opsz"), hbfont.get_var_coords_normalized()))
        results[w] = dict(
            h=sum(hbfont.get_glyph_h_advance(font.getGlyphID(n)) != ref["hmtx"][n][0]
                  for n in names),
            v=sum(-hbfont.get_glyph_v_advance(font.getGlyphID(n)) != exports[w]["vmtx"][n][0]
                  for n in names),
            phantom=0, position=0, absolute=0, exact=0, static=0, distribution=Counter(), errors=array("d"),
        )
    a = source.scale * SCALE
    for n in names:
        g = font["glyf"][n]
        assert getattr(g, "xMin", 0) == font["hmtx"][n][1], n
        if g.numberOfContours:
            points, delta, shifts = source.geometry(n)
        base, ctrl = font["glyf"]._getCoordinatesAndControls(
            n, font["hmtx"].metrics, font["vmtx"].metrics)
        terms = [(v.axes, GlyphCoordinates(iup_delta(v.coordinates, base, ctrl.endPts)))
                 for v in font["gvar"].variations[n]]
        for w, ref in refs.items():
            r = results[w]
            coords = base.copy()
            for axes, d in terms:
                scalar = supportScalar(locations[w], axes)
                if scalar:
                    coords += d * scalar
            coords.toInt()
            if (coords[-3][0] - coords[-4][0] != ref["hmtx"][n][0] or
                    coords[-2][1] - coords[-1][1] != exports[w]["vmtx"][n][0]):
                r["phantom"] += 1
            static = exports[w]["glyf"][n]
            assert signature(g) == signature(static), (n, size, w)
            if not g.numberOfContours:
                r["distribution"][0] += 1
                continue
            t = positions[w]
            shift = shifts[size] - shifts[14]
            r["position"] = max(r["position"], abs(round(shift) - shift))
            distance = 0
            for (x, y), (u, v), (du, dv), (sx, sy) in zip(
                    coords[:-4], points, delta, static.coordinates, strict=True):
                r["errors"].append(max(abs(x - round(shift) - (a * (u + t * du) + shifts[14])),
                                 abs(y - (a * (v + t * dv) + BASELINE))))
                r["absolute"] = max(r["absolute"], abs(x - (a * (u + t * du) + shifts[size])),
                                    abs(y - (a * (v + t * dv) + BASELINE)))
                distance = max(distance, abs(x - sx), abs(y - sy))
            r["distribution"][distance] += 1
            r["static"] = max(r["static"], distance)
    for r in results.values():
        values = sorted(r.pop("errors"))
        r["exact"], r["median"], r["p95"] = (values[ceil(len(values)*q)-1] for q in (1, .5, .95))
    return size, results


def within_limits(size, weight, result):
    # Regression bounds detect a wrong master or curve, not fitting targets.
    endpoint = weight in (100, 800)
    return (result["static"] <= (0 if endpoint and size == 14 else 1)
            and result["exact"] <= (0.5 if endpoint else 1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=MASTER)
    parser.add_argument("--ends", action="store_true")
    args = parser.parse_args()
    if not BASELINE_DIR.is_dir():
        parser.error(f"Missing reference fonts: {BASELINE_DIR}")
    groups = [[100, 800]] if args.ends else [[100, 200, 300, 400], [500, 600, 700, 800]]
    failed = False
    with ProcessPoolExecutor(max_workers=4) as pool:
        for size, rows in pool.map(check, [(args.path, size, group)
                                           for size in (14, 32) for group in groups]):
            for w, r in rows.items():
                print(size, w, r, flush=True)
                failed |= bool(r["phantom"] or r["h"] or r["v"])
                failed |= not within_limits(size, w, r)
    raise SystemExit(int(failed))
