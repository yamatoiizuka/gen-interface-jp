"""Prototype: build single-span Japanese glyphs straight from Noto's two masters.

Run after font.variable_direct and font.variable_inter:

    PYTHONPATH=src python scripts/prototype_noto_master.py 0

The argument is the IUP tolerance in font units. It replaces the Japanese
glyphs of the two-axis VF, writes the result under dist/variable/prototype/
and reports sizes and per-weight differences. See
docs/VARIABLE_MASTER_DESIGN.ja.md.
"""
import sys, os, statistics
from collections import Counter
from pathlib import Path
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.iup import iup_delta, iup_delta_optimize
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from font.build import NOTO_VARIABLE, WEIGHTS, SCALE
from font.variable import GRID
from font.variable_direct import master_path
from font.variable_inter import OUTPUT

from font.build import DIST
OUT = str(Path(DIST) / "variable" / "prototype") + "/"
Path(OUT).mkdir(parents=True, exist_ok=True)
LO, HI = {"wght": (-1.0, -1.0, 0.0)}, {"wght": (0.0, 1.0, 1.0)}
WS = list(range(100, 801, 100))
tol = float(sys.argv[1])
A = 2.048 * SCALE

nf = TTFont(NOTO_VARIABLE); nset = set(nf.getGlyphOrder())
noto = hb.Font(hb.Face(Path(NOTO_VARIABLE).read_bytes()))
def t(w): noto.set_variations({"wght": w}); return noto.get_var_coords_normalized()[0]
nw = {w: x for w, _, x in WEIGHTS}
T = {w: t(nw[w]) for w in WS}
K = T[400]
WANT = {w: (-(T[400] - T[w]) / T[400] if w < 400 else (T[w] - T[400]) / (1 - T[400])) for w in WS}
gen = hb.Font(hb.Face(OUTPUT.read_bytes()))
def have(w): gen.set_variations({"wght": w}); return gen.get_var_coords_normalized()[0]
HAVE = {w: have(w) for w in WS}

masters = {w: TTFont(master_path(next(p for f, ww, _, p in GRID if ww == w and f["interOpsz"] == 14))) for w in WS}
def coords(font, n):
    co, ctrl = font["glyf"]._getCoordinatesAndControls(n, font["hmtx"].metrics, font["vmtx"].metrics)
    return co, ctrl.endPts

f = TTFont(OUTPUT); gv = f["gvar"].variations; gly = f["glyf"]
hm, vm = f["hmtx"].metrics, f["vmtx"].metrics
mo = masters[400].getGlyphOrder()
kinds = ("vs static, current avar", "vs static, Japanese positions", "vs Noto, current avar", "vs Noto, Japanese positions")
errs = {k: {w: [] for w in WS} for k in kinds}
count = 0; pts = [0, 0]; why = Counter(); fitres = Counter()
for a, b in zip(f.getGlyphOrder(), mo):
    vs = gv.get(a) or []
    if gly[a].numberOfContours <= 0: continue
    lo = [v for v in vs if v.axes == LO]; hi = [v for v in vs if v.axes == HI]
    if len(lo) != 1 or len(hi) != 1 or any("wght" in v.axes and len(v.axes) > 1 for v in vs): continue
    B, ends = coords(f, a)
    refs = {w: coords(masters[w], b)[0] for w in WS}
    if any(len(r) != len(B) for r in refs.values()): continue
    L = iup_delta(lo[0].coordinates, B, ends); H = iup_delta(hi[0].coordinates, B, ends)
    def aligned(w, ph):
        s = ph - refs[w][-4][0]
        return [(x + s, y) for x, y in refs[w][:-4]]
    Tm = aligned(100, B[-4][0] + L[-4][0]); Rm = aligned(400, B[-4][0])
    if Tm == [(x + dx, y + dy) for (x, y), (dx, dy) in zip(B[:-4], L[:-4])] and Rm == list(B[:-4]):
        continue  # Inter glyphs
    if b not in nset or nf["glyf"][b].numberOfContours <= 0: why["no Noto glyph"] += 1; continue
    P, nends = coords(nf, b)
    if len(P) != len(B) or len(nf["gvar"].variations[b]) != 1: why["different structure"] += 1; continue
    D = iup_delta(nf["gvar"].variations[b][0].coordinates, P, nends)
    def exact(k): return [(A * (x + k * dx), A * (y + k * dy)) for (x, y), (dx, dy) in zip(P[:-4], D[:-4])]
    def offset(w, k, ph):
        m = aligned(w, ph); e = exact(k)
        ox = statistics.fmean(u - x for (u, _), (x, _) in zip(m, e)); oy = statistics.fmean(v - y for (_, v), (_, y) in zip(m, e))
        res = max(max(abs(u - x - ox), abs(v - y - oy)) for (u, v), (x, y) in zip(m, e))
        return (ox, oy), res, m
    oT, rT, _ = offset(100, 0, B[-4][0] + L[-4][0]); oE, rE, _ = offset(800, 1, B[-4][0] + H[-4][0])
    if max(rT, rE) > 2: why["not a plain scale of Noto"] += 1; continue
    fitres[round(max(rT, rE) * 2) / 2] += 1
    count += 1
    Ts = [(x + oT[0], y + oT[1]) for x, y in exact(0)]; Es = [(x + oE[0], y + oE[1]) for x, y in exact(1)]
    N = [(round(x + K * (u - x)), round(y + K * (v - y))) for (x, y), (u, v) in zip(Ts, Es)] + list(B[-4:])
    out = [v for v in vs if "wght" not in v.axes]; full = []
    for end, old, axes in ((Ts, L, LO), (Es, H, HI)):
        d = [(round(u - x), round(v - y)) for (u, v), (x, y) in zip(end, N[:-4])] + [(round(p), round(q)) for p, q in old[-4:]]
        opt = iup_delta_optimize(d, N, ends, tolerance=tol)
        pts[0] += sum(o is not None for o in opt); pts[1] += len(opt)
        full.append(iup_delta(opt, N, ends)); out.append(TupleVariation(dict(axes), opt))
    gly._setCoordinates(a, GlyphCoordinates(N), hm, vm)
    gv[a] = out
    for kind in kinds:
        pos = HAVE if "current" in kind else WANT
        for w in WS:
            k = pos[w]; d = full[0] if k < 0 else full[1]; k = abs(k)
            inst = [(round(x + k * dx), round(y + k * dy)) for (x, y), (dx, dy) in zip(N[:-4], d[:-4])]
            o, _, m = offset(w, T[w], N[-4][0] + round(k * d[-4][0]))
            target = m if "static" in kind else [(x + o[0], y + o[1]) for x, y in exact(T[w])]
            errs[kind][w].append(max(max(abs(x - u), abs(y - v)) for (x, y), (u, v) in zip(inst, target)))
p = OUT + f"noto{tol:g}.ttf"; f.save(p); size = os.path.getsize(p)
f = TTFont(p); f.flavor = "woff2"; f.save(p[:-3] + "woff2")
print(f"tol {tol:g}: glyphs {count} skipped {dict(why)} fit residual {sorted(fitres.items())}")
print(f"explicit points {pts} ttf {size} woff2 {os.path.getsize(p[:-3] + 'woff2')}", flush=True)
for kind in kinds:
    print(" ", kind)
    for w in WS:
        e = sorted(errs[kind][w])
        print(f"   {w}: median {statistics.median(e):.1f} p95 {e[int(len(e)*.95)]:.1f} max {e[-1]:.1f}", flush=True)
