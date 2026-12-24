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
    old = TTFont(path.parents[3] / "dist-baseline/ttf-0.8.1" / path.relative_to(DIST_TTF))
    new = TTFont(path)
    assert new.getGlyphOrder() == old.getGlyphOrder()
    changed = sorted(tag for tag in set(old.reader.keys()) | set(new.reader.keys())
                     if tag not in old or tag not in new or new.reader[tag] != old.reader[tag])
    fields = {}
    for tag in ("head", "hhea", "vhea", "OS/2"):
        a, b = vars(old[tag]), vars(new[tag])
        if tag == "OS/2":
            a, b = (dict(row, panose=vars(row["panose"])) for row in (a, b))
        fields[tag] = {k: (a.get(k), b.get(k)) for k in sorted(a.keys() | b.keys())
                       if a.get(k) != b.get(k)}
    empty = Counter()
    source, jp, positions = sources()
    prop = TTFont(WORK / "Thin" / (family["interPrefix"] + "-Noto.ttf"))
    a, t = SCALE * source.scale, positions[w]
    stats = Counter()
    origins = Counter()
    outliers = Counter()
    for n in old.getGlyphOrder():
        for tag in ("hmtx", "vmtx"):
            stats[tag] += old[tag][n][0] != new[tag][n][0]
        g, h = old["glyf"][n], new["glyf"][n]
        if n not in jp:
            stats["latin"] += (g.getCoordinates(old["glyf"]) != h.getCoordinates(new["glyf"])
                               or old["hmtx"][n] != new["hmtx"][n])
            continue
        old_top = getattr(g, "yMax", 0) + old["vmtx"][n][1]
        new_top = getattr(h, "yMax", 0) + new["vmtx"][n][1]
        origins[abs(new_top - old_top)] += 1
        if not g.numberOfContours:
            if old["hmtx"][n] != new["hmtx"][n]:
                empty[old["hmtx"][n][1], new["hmtx"][n][1]] += 1
            continue
        stats["lsb"] += h.xMin != new["hmtx"][n][1]
        stats["tsb"] += old["vmtx"][n][1] != new["vmtx"][n][1]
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
    return size, w, changed, fields, dict(empty), dict(stats), dict(sorted(origins.items())), dict(outliers)


if __name__ == "__main__":
    totals = Counter({d: 0 for d in range(4)})
    with ProcessPoolExecutor(max_workers=4) as pool:
        for row in pool.map(compare, GRID):
            totals.update(row[-2])
            print(*row, flush=True)
    print("Absolute Japanese origin differences:", dict(sorted(totals.items())))
