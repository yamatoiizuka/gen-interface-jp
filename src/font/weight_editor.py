"""Build the fonts and data for scripts/weight_editor.html.

The editor pairs Inter Variable with Noto Sans JP and lets the Japanese
endpoints move, including past Noto's own Thin and Black. Browsers clamp an
axis to its fvar range, so the Japanese font gets a wider, linear axis: its
value is 1000 times the position between Noto Thin (0) and Noto Black (1000).
"""

import json
import shutil
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.iup import iup_delta

from .build import (
    BASELINE_OFFSET,
    DISPLAY_TRACKING,
    DISPLAY_TRACKING_KANA,
    DIST,
    INTER_VARIABLE,
    INTER_VARIABLE_EDGE_WEIGHTS,
    NORMAL_TRACKING,
    NORMAL_TRACKING_KANA,
    NOTO_VARIABLE,
    SCALE,
    SOURCE_UPM,
    WEIGHTS,
)

OUT = Path(DIST) / "variable" / "weight-editor"
AXIS = "JPWT"
# How far the Japanese axis reaches past Noto Thin (0) and Noto Black (1).
LOW, HIGH = -0.08, 1.12


def extend_noto():
    font = TTFont(NOTO_VARIABLE)
    axes = font["fvar"].axes
    if [a.axisTag for a in axes] != ["wght"] or axes[0].defaultValue != axes[0].minValue:
        raise ValueError("Expected Noto Sans JP with one wght axis and a Thin default")
    noto_axis = (axes[0].minValue, axes[0].maxValue)
    noto_avar = dict(font["avar"].segments["wght"])
    glyf = font["glyf"]
    hm, vm = font["hmtx"].metrics, font["vmtx"].metrics
    variations = font["gvar"].variations
    for name in font.getGlyphOrder():
        tuples = variations.get(name) or []
        if not tuples:
            continue
        if len(tuples) != 1 or tuples[0].axes != {"wght": (0, 1, 1)}:
            raise ValueError(f"{name}: expected one Thin-to-Black tuple")
        coords, ctrl = glyf._getCoordinatesAndControls(name, hm, vm)
        delta = iup_delta(tuples[0].coordinates, coords, ctrl.endPts)
        base = GlyphCoordinates(
            [(x + LOW * dx, y + LOW * dy) for (x, y), (dx, dy) in zip(coords, delta)]
        )
        base.toInt()
        glyf._setCoordinates(name, base, hm, vm)
        span = HIGH - LOW
        variations[name] = [
            TupleVariation(
                {AXIS: (0, 1, 1)},
                [(round(span * dx), round(span * dy)) for dx, dy in delta],
            )
        ]
    axis = axes[0]
    axis.axisTag = AXIS
    axis.minValue = axis.defaultValue = LOW * 1000
    axis.maxValue = HIGH * 1000
    font["fvar"].instances = []
    # Linear axis: the editor does Noto's weight mapping itself.
    for tag in ("avar", "STAT"):
        if tag in font:
            del font[tag]
    # Noto swaps in a tighter palt above Bold. Gen uses the baseline palt.
    for tag in ("GSUB", "GPOS"):
        table = font[tag].table
        if getattr(table, "FeatureVariations", None):
            table.FeatureVariations = None
            table.Version = 0x00010000
    return font, noto_axis, noto_avar


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    font, noto_axis, noto_avar = extend_noto()
    font.flavor = "woff2"
    font.save(OUT / "NotoSansJP-Editor.woff2")
    shutil.copyfile(INTER_VARIABLE, OUT / "InterVariable.ttf")

    inter = TTFont(INTER_VARIABLE)
    axes = {a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in inter["fvar"].axes}
    data = {
        "axis": AXIS,
        "range": [LOW, HIGH],
        "scale": SCALE,
        "baselineOffset": BASELINE_OFFSET / SOURCE_UPM,
        "tracking": {
            "normal": [NORMAL_TRACKING / SOURCE_UPM, NORMAL_TRACKING_KANA / SOURCE_UPM],
            "display": [DISPLAY_TRACKING / SOURCE_UPM, DISPLAY_TRACKING_KANA / SOURCE_UPM],
        },
        "noto": {"axis": noto_axis, "avar": sorted(noto_avar.items())},
        "inter": {
            "wght": axes["wght"],
            "opsz": axes["opsz"],
            "avar": sorted(inter["avar"].segments["wght"].items()),
        },
        # The release as it stands, for the side-by-side comparison.
        "current": [
            {
                "weight": weight,
                "name": name,
                "noto": noto,
                "inter": INTER_VARIABLE_EDGE_WEIGHTS.get(name, {}).get("wght", weight),
            }
            for weight, name, noto in WEIGHTS
        ],
    }
    (OUT / "editor.json").write_text(json.dumps(data, indent=1))
    print(OUT, flush=True)


if __name__ == "__main__":
    build()
