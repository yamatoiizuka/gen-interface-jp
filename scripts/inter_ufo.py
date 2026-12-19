"""Run with Inter's own locked Python toolchain inside its source checkout."""
from pathlib import Path
import shutil
import subprocess
import tempfile

import defcon
from fontTools.designspaceLib import DesignSpaceDocument
from ufo2ft.filters import loadFilters


def compile_inter():
    editable = Path("build/ufo-editable/Inter-Roman.designspace")
    if not editable.exists():
        raise FileNotFoundError(editable)
    # Work on copies. Upstream's editable target leaves decomposition for
    # later, but static interpolation expects already decomposed masters.
    stage = Path(tempfile.mkdtemp(dir="build", prefix="gen-ufo-"))
    stage = stage.resolve().relative_to(Path.cwd())
    doc = DesignSpaceDocument.fromfile(editable)
    for source in doc.sources:
        target = stage / Path(source.path).name
        shutil.copytree(source.path, target)
        font = defcon.Font(target)
        before, after = loadFilters(font)
        for apply_filter in before + after:
            apply_filter(font)
        font.lib.pop("com.github.googlei18n.ufo2ft.filters", None)
        font.save()
        source.path = str(target.resolve())
    (stage / "features").symlink_to("../../src/features", target_is_directory=True)
    design = stage / editable.name
    doc.write(design)
    output = stage / "fonts"
    targets = [output / "var/InterVariable.ttf"]
    for family in ("Inter", "InterDisplay"):
        for name in ("ExtraLight", "Light", "Regular", "Medium", "SemiBold", "Bold"):
            targets.append(output / "static-hinted" / f"{family}-{name}.ttf")
    subprocess.run(["make", "-j4", "-o", str(design), f"UFODIR={stage}",
                    f"FONTDIR={output}", *map(str, targets)], check=True)
    (Path("build") / "gen-inter-path.txt").write_text(str(output.resolve()))
    print(output)


if __name__ == "__main__":
    compile_inter()
