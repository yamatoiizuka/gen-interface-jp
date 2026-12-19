"""Two outputs from Inter's UFO build and editable Noto endpoint outlines."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import build as pipeline
from .noto_ufo import OUTPUT as NOTO
from .variable import GRID, VF, WEIGHTS, build

ROOT = NOTO.parent.parent
INTER_BUILD = ROOT / "inter-9221beed3" / "build"


def inter_fonts():
    return Path((INTER_BUILD / "gen-inter-path.txt").read_text().strip())


STATIC = ROOT / "release-static"
MASTERS = ROOT / "masters"


def source_grid(folder):
    return [(f, w, name, folder / p.parent.name / p.name) for f, w, name, p in GRID]


def make_weight(row):
    # Each worker is a private subprocess. Use the generated VFs for all
    # vendor reads, including the baseline palt and vhal feature caches.
    inter_dir = inter_fonts()
    pipeline.NOTO_VARIABLE = str(NOTO)
    pipeline.INTER_VARIABLE = str(inter_dir / "var" / "InterVariable.ttf")
    weight, name, noto = row
    work = ROOT / "work" / name
    source = pipeline._bake_noto_instance(
        weight, name, noto, inst_path=str(work / "Noto.ttf")
    )
    for f, w, _, path in GRID:
        if w != weight:
            continue
        variable = pipeline._build_inter_variable_instance(f, w, name, str(work))
        static = inter_dir / "static-hinted" / (f["interPrefix"] + "-" + name + ".ttf")
        if name in pipeline.INTER_VARIABLE_EDGE_WEIGHTS:
            static = Path(variable)
        for folder, inter in [(STATIC, static), (MASTERS, Path(variable))]:
            target = folder / path.parent.name / path.name
            target.parent.mkdir(parents=True, exist_ok=True)
            pipeline.build_family(
                f, w, name, source, inter_path=str(inter),
                prop_path=str(work / (f["interPrefix"] + "-Noto.ttf")),
                final_path=str(target),
            )
            print("Built", target, flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(pool.map(make_weight, WEIGHTS))
    build(source_grid(MASTERS), ROOT / VF.name, direct=True)
