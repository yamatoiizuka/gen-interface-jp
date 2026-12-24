"""Compare regenerated static fonts to the saved 0.8.1 tree and exact Noto."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

from fontTools.ttLib import TTFont

from font.build import SCALE, DIST_TTF
from font.noto_master import BASELINE, MASTER, NotoSource, WORK, noto_positions
from font.variable import GRID


@lru_cache
def sources():
    return NotoSource(), set(TTFont(MASTER).getGlyphOrder()), noto_positions()


def compare(row):
    family, w, _, path = row
    size = family["interOpsz"]
    old = TTFont(path.parents[2] / "ttf-0.8.1" / path.relative_to(DIST_TTF))
    new = TTFont(path)
    assert new.getGlyphOrder() == old.getGlyphOrder()
    changed = [tag for tag in old.reader.keys() if new.reader[tag] != old.reader[tag]]
    source, jp, positions = sources()
    prop = TTFont(WORK / "Thin" / (family["interPrefix"] + "-Noto.ttf"))
    a, t = SCALE * source.scale, positions[w]
    stats = Counter()
    outliers = Counter()
    for n in old.getGlyphOrder():
        for tag in ("hmtx", "vmtx"):
            stats[tag] += old[tag][n][0] != new[tag][n][0]
        g, h = old["glyf"][n], new["glyf"][n]
        if n not in jp:
            stats["latin"] += (g.getCoordinates(old["glyf"]) != h.getCoordinates(new["glyf"])
                               or old["hmtx"][n] != new["hmtx"][n])
            continue
        if not g.numberOfContours:
            continue
        stats["lsb"] += h.xMin != new["hmtx"][n][1]
        stats["tsb"] += old["vmtx"][n][1] != new["vmtx"][n][1]
        origin = abs(old["vmtx"][n][1] + g.yMax - new["vmtx"][n][1] - h.yMax)
        stats["origin"] += origin != 0
        stats["max_origin"] = max(stats["max_origin"], origin)
        points, delta, shifts = source.geometry(n)
        move = round(shifts[size] - shifts[14])
        base = n.removesuffix(".ss09").removesuffix(".orig")
        # Pre-merge palt already moved the outline. Isolate tracking and
        # glyphSpacing from the two independent rounding steps in old lsb.
        tracking = SCALE * (prop["hmtx"][base][1] - prop["glyf"][base].xMin)
        left = old["hmtx"][n][1] - g.xMin
        error = raw = shape = absolute = 0
        for (x, y), (ox, oy), (u, v), (du, dv) in zip(
                h.coordinates, g.coordinates, points, delta, strict=True):
            exact_x = a * (u + t * du)
            ey = abs(y - (a * (v + t * dv) + BASELINE))
            shape = max(shape, abs(x - move - (exact_x + shifts[14])), ey)
            absolute = max(absolute, abs(x - (exact_x + shifts[size])), ey)
            point_error = max(abs(x - ox - left), abs(y - oy))
            if point_error > error:
                error = point_error
                at_worst = abs(x - ox - round(tracking))
            raw = max(raw, abs(x - ox - round(tracking)), abs(y - oy))
        if error > 2:
            outliers[at_worst, abs(left - round(tracking))] += 1
        for key, value in (("shape", shape), ("absolute", absolute), ("display", error),
                           ("outline", raw), ("bearing", abs(left - round(tracking)))):
            stats[key] = max(stats[key], value)
    return size, w, changed, dict(stats), dict(outliers)


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=4) as pool:
        for row in pool.map(compare, GRID):
            print(*row, flush=True)
