"""Regression tests for the direct VF grid."""
from fontTools.misc.fixedTools import floatToFixedToFloat
from fontTools.ttLib import TTFont, newTable

from font.variable import GRID, _setup_axes_and_instances, grid_model, location


def test_regular_has_a_dedicated_instance_name():
    font = TTFont()
    names = font["name"] = newTable("name")
    names.setName("Regular", 2, 3, 1, 0x409)
    names.setName("Thin", 17, 3, 1, 0x409)
    _setup_axes_and_instances(font, GRID, default=0)
    ids = {(i.coordinates["wght"], i.coordinates["opsz"]): i.subfamilyNameID
           for i in font["fvar"].instances}
    assert len(set(ids.values())) == len(GRID)
    assert ids[100, 14] == 17
    assert 256 <= ids[400, 14] <= 32767
    assert names.getDebugName(ids[400, 14]) == names.getDebugName(2) == "Regular"
    assert names.getDebugName(ids[400, 32]) == "Display Regular"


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
    model = grid_model(["wght", "opsz"], [i / 7 for i in range(8)])
    values = [location(f, w)["opsz"] * w for f, w, *_ in GRID]
    assert model.interpolateFromMasters({"wght": 4.5 / 7, "opsz": 0.5}, values) == 550 * 23


def test_direct_sources_are_isolated(tmp_path, monkeypatch):
    from font import variable_direct as direct

    monkeypatch.setattr(direct, "DIRECT", tmp_path)
    monkeypatch.setattr(direct, "MASTERS", tmp_path / "masters")
    calls = []
    monkeypatch.setattr(direct, "build", lambda *args, **kw: calls.append((args, kw)))
    direct.compile_variable()
    doc = direct.DesignSpaceDocument.fromfile(tmp_path / "GenInterfaceJP.designspace")
    assert len(doc.sources) == len(doc.instances) == len(GRID) == 16
    assert doc.findDefault().name == "GenInterfaceJP-Thin"
    assert calls == [((direct.direct_grid(), tmp_path / direct.VF.name), {})]
    for src, (family, w, _, path) in zip(doc.sources, GRID):
        assert src.path == str(tmp_path / "masters" / path.parent.name / path.name)
        assert src.designLocation == {"Weight": w, "Optical size": family["interOpsz"]}
