"""Regression tests for the local VF experiment."""
from fontTools.misc.fixedTools import floatToFixedToFloat

from font.variable import GRID, grid_model, location


def test_named_locations_survive_f2dot14_rounding():
    model = grid_model(["wght", "opsz"])
    values = [w * 13 % 23 + f["interOpsz"] for f, w, *_ in GRID]
    deltas = model.getDeltas(values, round=round)
    # Peak and support coordinates are serialized as F2DOT14.
    for support in model.supports:
        for tag, triple in support.items():
            support[tag] = tuple(floatToFixedToFloat(x, 14) for x in triple)
    for coords, expected in zip(model.origLocations, values):
        point = {k: floatToFixedToFloat(v, 14) for k, v in coords.items()}
        assert model.interpolateFromDeltas(point, deltas) == expected


def test_bilinear_interpolation():
    model = grid_model(["wght", "opsz"])
    values = [location(f, w)["opsz"] * w for f, w, *_ in GRID]
    assert model.interpolateFromMasters({"wght": 0.375, "opsz": 0.5}, values) == 550 * 23


def test_direct_sources_are_isolated(tmp_path, monkeypatch):
    from font import variable_direct as direct

    monkeypatch.setattr(direct, "DIRECT", tmp_path)
    monkeypatch.setattr(direct, "MASTERS", tmp_path / "masters")
    calls = []
    monkeypatch.setattr(direct, "build", lambda *args, **kw: calls.append((args, kw)))
    direct.compile_variable()
    doc = direct.DesignSpaceDocument.fromfile(tmp_path / "GenInterfaceJP.designspace")
    assert len(doc.sources) == len(doc.instances) == len(GRID) == 16
    assert doc.findDefault().name == "GenInterfaceJP-Regular"
    assert calls == [((direct.direct_grid(), tmp_path / direct.VF.name), {"direct": True})]
    for src, (family, w, _, path) in zip(doc.sources, GRID):
        assert src.path == str(tmp_path / "masters" / path.parent.name / path.name)
        assert src.designLocation == {"Weight": w, "Optical size": family["interOpsz"]}


def test_compact_peaks_preserve_spacing_and_optical_terms():
    from types import SimpleNamespace
    from fontTools.ttLib.tables.TupleVariation import TupleVariation
    from font.variable_compact import weight_map, reduce_peaks

    mapping = weight_map()
    peaks = list(mapping.values())
    assert peaks[0] == 0 and peaks[-1] == 1 and peaks == sorted(set(peaks))
    model = grid_model(["wght", "opsz"], peaks)
    assert model.origLocations[0] == {}
    glyph = SimpleNamespace(numberOfContours=1)
    terms = [TupleVariation({"wght": (0, t, 1)}, [(round(100*t), 0)] + [(0, 0)]*4)
             for t in peaks[1:]]
    optical = TupleVariation({"opsz": (0, 1, 1)}, [(1, 0)]*5)
    terms.append(optical)
    terms[0].coordinates[-3] = (1, 0)
    assert reduce_peaks(glyph, terms) is None
    terms[0].coordinates[-3] = (0, 0)
    terms[0].coordinates[0] = (50, 0)
    assert reduce_peaks(glyph, terms) is None
    terms[0].coordinates[0] = (14, 0)
    assert reduce_peaks(glyph, terms) <= 1
    assert len(terms) == 2 and terms[0] is optical
    assert terms[1].axes == {"wght": (0, 1, 1)}
