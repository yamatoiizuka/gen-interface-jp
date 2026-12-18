"""Compare combined and opsz-pinned variable fonts with the same encoder."""
from concurrent.futures import ProcessPoolExecutor
import argparse
from functools import partial
import json

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

from .variable import OUT, VF, GRID


def encode(opsz, *, out=OUT):
    path = out / VF.name
    font = TTFont(path)
    if opsz:
        path = out / f"opsz-{opsz}.ttf"
        font = instantiateVariableFont(font, {"opsz": opsz}, inplace=True)
        font.save(path)
    woff = path.with_suffix(".woff2")
    font.flavor = "woff2"
    font.save(woff)
    print(woff.name, woff.stat().st_size, flush=True)
    return {path.name: path.stat().st_size, woff.name: woff.stat().st_size}


if __name__ == "__main__":
    from .variable_direct import DIRECT, direct_grid
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--direct", action="store_true")
    direct = parser.parse_args().direct
    grid, out = (direct_grid(), DIRECT) if direct else (GRID, OUT)
    sizes = {"static_ttf": sum(p.stat().st_size for *_, p in grid)}
    with ProcessPoolExecutor(max_workers=3) as pool:
        for result in pool.map(partial(encode, out=out), [None, 14, 32]):
            sizes.update(result)
    (out / "sizes.json").write_text(json.dumps(sizes, indent=2))
