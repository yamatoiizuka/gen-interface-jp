"""Estimate how far Latin drifts when the weight curve follows the Japanese.

    PYTHONPATH=src python scripts/estimate_inter_masters.py

With the shared axis mapped for Noto, Inter interpolated between a subset of
its named weights no longer lands on Inter's own curve. This prints the
drift per Gen weight for each number of Inter masters, as the curve
difference times the size of Inter's outline deltas. It builds no font. See
docs/VARIABLE_MASTER_DESIGN.ja.md.
"""
import itertools
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib.iup import iup_delta

from font.build import INTER_VARIABLE, NOTO_VARIABLE, WEIGHTS
from font.variable_inter import inter_weight

noto = hb.Font(hb.Face(Path(NOTO_VARIABLE).read_bytes()))
inter = hb.Font(hb.Face(Path(INTER_VARIABLE).read_bytes()))


def noto_position(w):
    noto.set_variations({"wght": w})
    return noto.get_var_coords_normalized()[0]


def inter_position(w):
    inter.set_variations({"wght": inter_weight(w)})
    return inter.get_var_coords_normalized()[1]


GEN = [w for w, _, _ in WEIGHTS]
T = {w: noto_position(n) for w, _, n in WEIGHTS}
REGULAR = 400
# The shared axis follows the Japanese; Inter still needs its own position.
SHARED = {w: (T[w] - T[REGULAR]) / (T[REGULAR] if w < REGULAR else 1 - T[REGULAR]) for w in GEN}
NEEDED = {w: inter_position(w) for w in GEN}

font = TTFont(INTER_VARIABLE)
glyf, hmtx = font["glyf"], font["hmtx"].metrics
size = {-1: [], 1: []}
for name, tuples in font["gvar"].variations.items():
    if glyf[name].numberOfContours <= 0:
        continue
    coords, ctrl = glyf._getCoordinatesAndControls(name, hmtx)
    for side, span in ((-1, (-1.0, -1.0, 0.0)), (1, (0.0, 1.0, 1.0))):
        total = [(0, 0)] * len(coords)
        for t in tuples:
            if t.axes.get("wght") == span:  # weight plus weight x opsz: Display
                d = iup_delta(t.coordinates, coords, ctrl.endPts)
                total = [(a + c, b + e) for (a, b), (c, e) in zip(total, d)]
        size[side].append(max(max(abs(a), abs(b)) for a, b in total[:-4]))
P95 = {s: sorted(v)[int(len(v) * 0.95)] for s, v in size.items()}
print("Inter delta per unit of normalized weight, 95th percentile glyph:", P95)
print("positions:", {w: (round(SHARED[w], 4), round(NEEDED[w], 4)) for w in GEN})


def drift(masters):
    out = {}
    for w in GEN:
        if w in masters:
            out[w] = 0.0
            continue
        a = max(m for m in masters if m < w)
        b = min(m for m in masters if m > w)
        got = NEEDED[a] + (NEEDED[b] - NEEDED[a]) * (SHARED[w] - SHARED[a]) / (SHARED[b] - SHARED[a])
        out[w] = abs(got - NEEDED[w]) * P95[-1 if w < REGULAR else 1]
    return out


ends = {GEN[0], REGULAR, GEN[-1]}
middle = [w for w in GEN if w not in ends]
for count in range(len(middle) + 1):
    best = min(
        ((drift(ends | set(extra)), extra) for extra in itertools.combinations(middle, count)),
        key=lambda r: max(r[0].values()),
    )
    print(f"{len(ends) + count} masters, added {list(best[1])}:",
          " ".join(f"{w}:{v:.1f}" for w, v in best[0].items() if w not in ends))
