"""Generate masters from the two vendor VFs without reading release TTFs."""
from concurrent.futures import ProcessPoolExecutor
from fontTools.designspaceLib import DesignSpaceDocument

from . import build as pipeline
from .variable import GRID, ROOT, WEIGHTS, VF, build

DIRECT = ROOT / "direct"
WORK = DIRECT / "work"
MASTERS = DIRECT / "masters"


def master_path(path):
    return MASTERS / path.parent.name / path.name


def make_weight(row):
    weight, name, noto = row
    work = WORK / name
    source = pipeline._bake_noto_instance(
        weight, name, noto, inst_path=str(work / "Noto.ttf")
    )
    shifts = {}
    with pipeline._noto_geometry_instance(noto) as instance:
        for family, w, _, path in GRID:
            if w != weight:
                continue
            target = master_path(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            inter = pipeline._build_inter_variable_instance(family, w, name, str(work))
            pipeline.build_family(
                family, w, name, instance, source, normal_shifts=shifts, inter_path=inter,
                prop_path=str(work / (family["interPrefix"] + "-Noto.ttf")),
                final_path=str(target),
            )
            print("Master", target, flush=True)


def direct_grid():
    return [(f, w, name, master_path(p)) for f, w, name, p in GRID]


def compile_variable():
    doc = DesignSpaceDocument()
    doc.addAxisDescriptor(name="Weight", tag="wght", minimum=100, default=100, maximum=800)
    doc.addAxisDescriptor(name="Optical size", tag="opsz", minimum=14, default=14, maximum=32)
    grid = direct_grid()
    for family, weight, name, path in grid:
        coords = {"Weight": weight, "Optical size": family["interOpsz"]}
        doc.addSourceDescriptor(path=str(path), name=path.stem, designLocation=coords,
                                familyName=family["familyName"], styleName=name)
        doc.addInstanceDescriptor(name=path.stem, designLocation=coords,
                                  familyName=family["familyName"], styleName=name)
    doc.write(DIRECT / "GenInterfaceJP.designspace")
    build(grid, DIRECT / VF.name)


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(pool.map(make_weight, WEIGHTS))
    compile_variable()
