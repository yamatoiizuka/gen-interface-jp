"""Independent endpoint check using only vendor data."""
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.varLib.instancer import instantiateVariableFont

from font import noto_master as nm
from font.build import _apply_tracking


def test_noto_geometry_and_tracking_without_build(monkeypatch):
    vendor = TTFont(nm.NOTO_VARIABLE)
    names = [vendor.getBestCmap()[ord(c)] for c in "東国鬱"]
    sub = subset.Subsetter()
    sub.populate(glyphs=names)
    sub.subset(vendor)
    thin, black = [instantiateVariableFont(vendor, {"wght": w}) for w in (100, 900)]

    # Han without palt: +61 tracking at 2048 UPM adds 30 on the left.
    layout = instantiateVariableFont(vendor, {"wght": 100})
    scale_upem(layout, 2048)
    original = layout["hmtx"].metrics.copy()
    _apply_tracking(layout, 61)
    grid = [({"interOpsz": size, "interPrefix": prefix}, 100, "Thin", prefix)
            for size, prefix in [(14, "Inter"), (32, "InterDisplay")]]
    monkeypatch.setattr(nm, "direct_grid", lambda: grid)
    inputs = {nm.NOTO_VARIABLE: vendor, nm.WORK / "Thin/Noto.ttf": {"hmtx": original}}
    for family, _, _, prefix in grid:
        inputs[prefix] = layout if prefix == "Inter" else {"hmtx": original}
        inputs[nm.WORK / "Thin" / (prefix + "-Noto.ttf")] = inputs[prefix]
    monkeypatch.setattr(nm, "TTFont", inputs.__getitem__)
    source = nm.NotoSource()
    for name in names:
        base, delta, shifts = source.geometry(name)
        assert shifts[14] == 30 * 0.925
        for t, ref in enumerate((thin, black)):
            expected = [(round((x * 2.048 + 30) * 0.925), round(y * 2.048 * 0.925 + 51))
                        for x, y in ref["glyf"][name].coordinates]
            scale = nm.SCALE * source.scale
            assert nm.adjusted_points(base, delta, shifts, scale, t, 14) == expected
            assert nm.adjusted_points(base, delta, shifts, scale, t, 32) == [
                (x - 28, y) for x, y in expected]
