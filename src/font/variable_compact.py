"""Lossy endpoint experiment, isolated from both production and direct outputs."""
import argparse
from collections import Counter
from math import floor

import uharfbuzz as hb
from fontTools.misc.fixedTools import floatToFixedToFloat
from fontTools.ttLib import TTFont
from fontTools.varLib.iup import iup_delta
from fontTools.varLib.models import piecewiseLinearMap

from .build import NOTO_VARIABLE, WEIGHTS
from .variable import VF, build, location
from .variable_direct import DIRECT, direct_grid

OUT = DIRECT.parent / "compact"
RAW = OUT / "all-peaks.ttf"


def weight_map():
    with TTFont(NOTO_VARIABLE) as source:
        mapping = source["avar"].segments["wght"]
    # Encode the Gen -> Noto calibration as a single monotone axis. Thin is
    # the origin so a single gvar tuple can cover the whole weight range.
    result = {}
    for w, _, noto in WEIGHTS:
        u = floatToFixedToFloat((noto - 100) / 800, 14)
        result[(w - 100) / 700] = floatToFixedToFloat(piecewiseLinearMap(u, mapping), 14)
    return result


def reduce_peaks(glyph, variations, tolerance=4):
    """Keep opsz and cross terms. Bound rounded coordinate errors at weight peaks."""
    peaks = [v for v in variations if set(v.axes) == {"wght"}]
    if len(peaks) != len(WEIGHTS) - 1 or glyph.numberOfContours <= 0:
        return None

    def full(v):
        if None not in v.coordinates:
            return v.coordinates
        # IUP never interpolates the four phantom points.
        coords = list(glyph.coordinates) + [(0, 0)] * 4
        return iup_delta(v.coordinates, coords, glyph.endPtsOfContours)

    last = max(peaks, key=lambda v: v.axes["wght"][1])
    endpoint = full(last)
    error = 0
    for v in peaks:
        t = v.axes["wght"][1]
        data = full(v)
        if data[-3][0] or data[-4][0]:
            return None
        for (x, y), (u, w) in zip(endpoint, data, strict=True):
            error = max(error, abs(floor(x * t + .5) - u), abs(floor(y * t + .5) - w))
            if error > tolerance:
                return None
    last.axes = {"wght": (0., 1., 1.)}
    variations[:] = [v for v in variations if "opsz" in v.axes] + [last]
    return error


def compact():
    font = TTFont(RAW)
    stats = Counter()
    for name, variations in font["gvar"].variations.items():
        stats[reduce_peaks(font["glyf"][name], variations)] += 1
    print("Maximum rounded delta error per glyph (None = retained)", stats, flush=True)
    target = OUT / VF.name
    font.save(target)
    print(target, target.stat().st_size, flush=True)
    candidate = hb.Font(hb.Face(target.read_bytes()))
    for family, w, _, path in direct_grid():
        candidate.set_variations(location(family, w))
        with TTFont(path) as master:
            differences = sum(candidate.get_glyph_h_advance(i) != master["hmtx"][n][0]
                              for i, n in enumerate(master.getGlyphOrder()))
            if differences:
                raise ValueError(f"{path.name}: {differences} advance mismatches")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-only", action="store_true",
                        help="Stop at the all-peaks input for variable_delivery")
    args = parser.parse_args()
    build(direct_grid(), RAW, direct=True, weight_map=weight_map())
    if not args.raw_only:
        compact()
