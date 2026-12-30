"""Stage only the static fonts and the shared release license for Workers."""

import base64
import json
import shutil
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

from font.build import DIST_TTF, FAMILIES, ROOT, WEIGHTS
from release.build import ofl_text, project_version
from release.coverage import character_presets


def subset_bytes(source: Path, text: str) -> bytes:
    """Preserve the same features and license names as the runtime subsetter."""
    selection = hb.SubsetInput()
    selection.layout_feature_tag_set.clear()
    selection.layout_feature_tag_set.invert()
    selection.name_id_set.update([13, 14, 16, 17])
    selection.unicode_set.update(map(ord, text))
    return hb.subset(hb.Face(source.read_bytes()), selection).blob.data


def main() -> None:
    output = Path(ROOT) / "dist" / "worker"
    assets = output / "assets"
    version = project_version()
    coverage = None
    files = {}
    for key, family in FAMILIES.items():
        for weight, name, _ in WEIGHTS:
            filename = f"{family['folderPrefix']}-{name}.ttf"
            source = Path(DIST_TTF) / family["familyName"] / filename
            if not source.is_file():
                raise SystemExit(f"Missing {source}. Run make font first.")
            with TTFont(source, lazy=True) as font:
                if (
                    font["name"].getDebugName(5) != f"Version {version}"
                    or font["name"].getDebugName(6) != filename[:-4]
                    or font["OS/2"].usWeightClass != weight
                    or "fvar" in font
                ):
                    raise SystemExit(f"Unexpected metadata in {source}. Run make font.")
                chars = set(font.getBestCmap())
                if coverage is not None and chars != coverage:
                    raise SystemExit(f"Inconsistent character coverage in {source}")
                coverage = chars
            files[assets / "_fonts" / key / f"{weight}.ttf"] = source

    presets = character_presets(coverage, require_jis=True)
    for dest, source in files.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        title = assets / "_titles" / dest.relative_to(assets / "_fonts")
        title.parent.mkdir(parents=True, exist_ok=True)
        title.write_bytes(subset_bytes(source, presets["jis1"]))
    (assets / "OFL.txt").write_text(ofl_text(), encoding="utf-8")
    manifest = {
        "version": version,
        "presets": presets,
        "characters": "".join(map(chr, sorted(coverage))),
        # Exercise Latin kerning, marks, punctuation and both cmap formats at startup.
        "sample": base64.b64encode(
            subset_bytes(assets / "_fonts" / "normal" / "400.ttf", "日AVe\u0301、。𠮷あ")
        ).decode("ascii"),
    }
    (output / "fonts.json").write_text(
        json.dumps(manifest, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Staged {len(files)} static fonts, version {version}, in {assets}")


if __name__ == "__main__":
    main()
