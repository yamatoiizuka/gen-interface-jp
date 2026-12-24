"""Encode a built variable font without changing its variation data."""
from fontTools.ttLib import TTFont


def encode(path):
    with TTFont(path) as font:
        font.flavor = "woff2"
        woff = path.with_suffix(".woff2")
        font.save(woff)
    print(path.name, path.stat().st_size, woff.name, woff.stat().st_size, flush=True)
