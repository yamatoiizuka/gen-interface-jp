"""Build the selected 2048 UPM VF and optional comparison fonts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy

from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.unicodedata import script

from .build import INTER_VARIABLE
from .variable import VF
from .variable_compact import RAW, reduce_peaks

ROOT = RAW.parent.parent / "delivery"
DEFAULT = "2048-A-exact"
OUT = ROOT / DEFAULT
# A preserves the 1000 UPM tolerances as fractions of an em. B keeps
# the same absolute numbers on the finer grid.
GRID_RATIOS = {DEFAULT: 2048 / 1000, "2048-A": 2048 / 1000, "2048-B": 1, "1000": 1}
# Maximum interpolation error per coordinate before IUP, then IUP tolerance.
PROFILES = {
    "baseline": (1.75, 2.5),
    "light": (1.25, 1.5),
    "medium": (0.75, 1),
    "strict": (0, 0),
}


def latin_names(font, vendor_names):
    def selected(cp):
        return (32 <= cp <= 126 or 160 <= cp <= 255 or
                0x2000 <= cp <= 0x206F or script(chr(cp)) == "Latn")

    cmap = font.getBestCmap()
    names = {n for cp, n in cmap.items() if selected(cp) and n in vendor_names}
    stems = names | {"f_f", "f_i", "f_l", "f_f_i", "f_f_l"}
    names.update(n for n in font.getGlyphOrder()
                 if n in vendor_names and n.split(".")[0] in stems)
    for n in list(names):
        glyph = font["glyf"][n]
        if glyph.isComposite():
            names.update(c.glyphName for c in glyph.components)
    if any(cmap.get(cp) not in names for cp in range(33, 127)):
        raise ValueError("Missing Inter ASCII coverage")
    if any(n in names for cp, n in cmap.items() if 0x3000 <= cp < 0xA000):
        raise ValueError("Latin selection includes Japanese glyphs")
    return names


def tiny_cross_term(v):
    if set(v.axes) != {"wght", "opsz"} or any(
        xy not in (None, (0, 0)) for xy in v.coordinates[-4:]
    ):
        return False
    moves = {xy for xy in v.coordinates[:-4] if xy is not None}
    return moves in ({(1, 0)}, {(-1, 0)})


def shift_origin(v, component):
    # Composite parents consume the actual child coordinates. Moving a child's
    # origin instead would displace e.g. the caron relative to its base.
    if component or set(v.axes) != {"opsz"}:
        return
    points = v.coordinates[:-4]
    if len(set(points)) != 1 or points[0][1]:
        return
    dx = points[0][0]
    v.coordinates[:-4] = [(0, 0)] * len(points)
    for i in (-4, -3):
        v.coordinates[i] = (v.coordinates[i][0] - dx, 0)


def simplify(variations, tolerance, *, exact_advance=False):
    """Find the fewest peaks covering the measured locations, including phantoms."""
    if not tolerance:
        return
    for cross in (False, True):
        terms = [v for v in variations
                 if "wght" in v.axes and ("opsz" in v.axes) == cross]
        # Only a complete set of seven local supports defines the sampled deltas.
        if len(terms) != 7:
            continue
        terms.sort(key=lambda v: v.axes["wght"][1])
        loc = [0] + [v.axes["wght"][1] for v in terms]
        coords = [[(0, 0)] * len(terms[0].coordinates)] + [v.coordinates for v in terms]

        # Right minus left phantom delta is the change in advance. Preserve
        # that difference independently for weight and weight × optical size.
        widths = [row[-3][0] - row[-4][0] for row in coords]

        def fits(i, j):
            for k in range(i + 1, j):
                # The peaks are F2Dot14 values. Compare slopes by cross
                # multiplication so there is no rounding at removed peaks.
                if exact_advance and (
                    (widths[k] - widths[i]) * (loc[j] - loc[i])
                    != (widths[j] - widths[i]) * (loc[k] - loc[i])
                ):
                    return False
                t = (loc[k] - loc[i]) / (loc[j] - loc[i])
                for (x, y), (u, w), (a, b) in zip(coords[i], coords[j], coords[k], strict=True):
                    if (abs(x + (u - x) * t - a) > tolerance or
                            abs(y + (w - y) * t - b) > tolerance):
                        return False
            return True

        best = [[0]]
        for j in range(1, len(loc)):
            best.append(min((best[i] + [j] for i in range(j) if fits(i, j)), key=len))
        keep = best[-1]
        for j, v in enumerate(terms, 1):
            if j not in keep:
                variations.remove(v)
                continue
            i = keep.index(j)
            v.axes["wght"] = (loc[keep[i - 1]], loc[j], loc[keep[min(i + 1, len(keep) - 1)]])


def tolerances(profile):
    if profile in GRID_RATIOS:
        return tuple(t * GRID_RATIOS[profile] for t in PROFILES["baseline"])
    return PROFILES[profile]


def optimize(vs, coords, ends, profile):
    peak, iup = tolerances(profile)
    simplify(vs, peak, exact_advance=profile == DEFAULT)
    for v in vs:
        phantom = v.coordinates[-4:]
        v.optimize(coords, ends, tolerance=iup)
        if None in v.coordinates:
            v.coordinates[-4:] = [xy if xy != (0, 0) else None for xy in phantom]


def controls(font, name):
    return font["glyf"]._getCoordinatesAndControls(
        name, font["hmtx"].metrics, font["vmtx"].metrics
    )


def encode(path):
    with TTFont(path) as font:
        font.flavor = "woff2"
        woff = path.with_suffix(".woff2")
        font.save(woff)
    print(path.name, path.stat().st_size, woff.name, woff.stat().st_size, flush=True)


def build_profile(grid, compare_latin=False):
    out = ROOT / grid
    out.mkdir(parents=True, exist_ok=True)
    font = TTFont(RAW)
    if font["head"].unitsPerEm != 2048:
        raise ValueError("Expected the 2048 UPM all-peaks input")
    with TTFont(INTER_VARIABLE) as inter:
        latin = latin_names(font, set(inter.getGlyphOrder()))
    print("Latin glyphs including components", len(latin), flush=True)
    glyf = font["glyf"]
    components = {c.glyphName for n in font.getGlyphOrder()
                  if glyf[n].isComposite() for c in glyf[n].components}
    data = font["gvar"].variations
    # Detect one-unit corrections on the source grid, before scaling can
    # turn a real two-unit adjustment into an apparent rounding correction.
    omit = {}
    reduced = 0
    for n, vs in data.items():
        # Apply the endpoint reduction in memory, without a compact TTF round trip.
        if reduce_peaks(glyf[n], vs) is not None:
            reduced += 1
        if n in latin:
            omit[n] = {i for i, v in enumerate(vs) if tiny_cross_term(v)}
        else:
            vs[:] = [v for v in vs if not tiny_cross_term(v)]
        if glyf[n].numberOfContours <= 0:
            continue
        coords, ctl = controls(font, n)
        for v in vs:
            v.calcInferredDeltas(coords, ctl.endPts)
            v.roundDeltas()
            shift_origin(v, n in components)

    print("Endpoint reductions", reduced, flush=True)
    if grid == "1000":
        scale_upem(font, 1000)
    font["post"].formatType = 3.0
    originals = {}
    for n, vs in data.items():
        if n in latin:
            originals[n] = vs
        elif glyf[n].numberOfContours > 0:
            coords, ctl = controls(font, n)
            optimize(vs, coords, ctl.endPts, grid)

    paths = []
    for profile in (PROFILES if compare_latin else ["strict"]):
        for n, original in originals.items():
            vs = deepcopy(original)
            if profile == "baseline":
                vs = [v for i, v in enumerate(vs) if i not in omit[n]]
            if glyf[n].numberOfContours > 0:
                coords, ctl = controls(font, n)
                optimize(vs, coords, ctl.endPts, profile)
            data[n] = vs
        target = out / (VF.name if profile == "strict" else profile + ".ttf")
        font.save(target)
        print(target, target.stat().st_size, flush=True)
        paths.append(target)
    return paths


def build(compare=False):
    paths = build_profile(DEFAULT)
    if compare:
        paths.extend(build_profile("2048-A"))
        paths.extend(build_profile("2048-B"))
        paths.extend(build_profile("1000", compare_latin=True))
    with ProcessPoolExecutor(max_workers=2) as pool:
        list(pool.map(encode, paths))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true",
                        help="Also build original 2048 A, 2048 B and the four 1000 UPM profiles")
    build(parser.parse_args().compare)
