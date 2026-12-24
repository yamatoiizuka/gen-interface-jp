"""Compare regenerated static fonts to the saved 0.8.1 tree."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

from fontTools.ttLib import TTFont

from font.build import DIST_TTF
from font.noto_master import MASTER
from font.variable import GRID


@lru_cache
def japanese():
    return set(TTFont(MASTER).getGlyphOrder())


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
    jp = japanese()
    stats = Counter()
    origins = Counter()
    display = Counter()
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
        left = old["hmtx"][n][1] - g.xMin
        error = max(max(abs(x - ox - left), abs(y - oy))
                    for (x, y), (ox, oy) in zip(h.coordinates, g.coordinates, strict=True))
        display[error] += 1
    return size, w, changed, fields, dict(empty), dict(stats), dict(sorted(origins.items())), dict(sorted(display.items()))


if __name__ == "__main__":
    totals = Counter({d: 0 for d in range(4)})
    positions = Counter()
    with ProcessPoolExecutor(max_workers=4) as pool:
        for row in pool.map(compare, GRID):
            positions.update(row[-1])
            totals.update(row[-2])
            print(*row, flush=True)
    print("Absolute Japanese origin differences:", dict(sorted(totals.items())))
    print("Visible outline differences (nonempty):", dict(sorted(positions.items())))
