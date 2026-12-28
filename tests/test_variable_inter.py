"""Guard the delivery profile and the priority of overlapping CSS ranges."""

import json
from io import BytesIO
from pathlib import Path

import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from font.build import INTER_VARIABLE
from font.noto_master import MASTER
from font.variable import GRID, location, noto_positions, weight_map
from font.variable_direct import direct_grid, master_path, MASTERS
from font.variable_inter import OUTPUT
from font.variable_yaku import PUNCTUATION_AXIS, OUTPUT as PUNCTUATION_VF
from webfont.variable import DEST, OUTPUT as MICRO, parse_range, plan, spacing_codepoints
from font.variable_micro import kana_pairs


def test_weight_calibration():
    peaks = list(noto_positions().values())
    assert peaks == sorted(set(peaks)) and (peaks[0], peaks[-1]) == (0, 1)


def test_google_rule_priority():
    requested = {ord(c) for c in "N A日点月"} | {0x10FFFF}
    rules = plan(requested)
    assert len(rules) == 125
    assert set().union(*(s for _, s in rules)) == requested
    assert ord("N") in rules[117][1] and ord(" ") in rules[119][1]
    assert {ord(c) for c in "日点月"} <= rules[118][1]
    assert {ord(c) for c in "N A"} <= rules[123][1]
    assert rules[124][1] == {0x10FFFF}
    for text, points in rules:
        assert points == requested & parse_range(text)


@pytest.mark.skipif(not OUTPUT.exists(), reason="Run font.variable_inter first")
def test_inter_axis_in_built_font():
    gen = hb.Font(hb.Face(OUTPUT.read_bytes()))
    axis = gen.face.axis_infos[0]
    assert [a.tag for a in gen.face.axis_infos] == ["wght", "opsz"]
    assert (axis.min_value, axis.default_value, axis.max_value) == (100, 100, 800)
    optical = gen.face.axis_infos[1]
    assert (optical.min_value, optical.default_value, optical.max_value) == (14, 14, 32)
    for w, peak in noto_positions().items():
        gen.set_variations({"wght": w})
        assert gen.get_var_coords_normalized()[0] == peak
    with TTFont(OUTPUT) as font:
        assert font["avar"].segments["wght"] == weight_map(font)
        names = font["name"]
        assert names.getDebugName(3).endswith(";GenInterfaceJPVariable-Thin")
        assert names.getDebugName(1) == names.getDebugName(4) == "Gen Interface JP Variable Thin"
        assert (names.getDebugName(16), names.getDebugName(17)) == ("Gen Interface JP Variable", "Thin")
        assert (names.getDebugName(6), names.getDebugName(25)) == (
            "GenInterfaceJPVariable-Thin", "GenInterfaceJPVariable")
        assert font["OS/2"].usWeightClass == 100
        assert "Thin" not in names.getDebugName(10)
        assert "Inter Regular" not in names.getDebugName(10)
        assert "Inter Weight" not in {r.toUnicode() for r in names.names}



@pytest.mark.skipif(not OUTPUT.exists(), reason="Run font.variable_inter first")
def test_weight_range_clamps_both_scripts():
    gen = hb.Font(hb.Face(OUTPUT.read_bytes()))
    inter = hb.Font(hb.Face(Path(INTER_VARIABLE).read_bytes()))

    def measure(font, w, char):
        font.set_variations({"wght": w})
        gid = font.get_nominal_glyph(ord(char))
        box = font.get_glyph_extents(gid)
        return font.get_glyph_h_advance(gid), box.x_bearing, box.width, box.height

    for inside, outside in ((100, 50), (800, 900)):
        for char in "東あa":
            assert measure(gen, outside, char) == measure(gen, inside, char)
        # Latin stays within one unit of Inter at 125 and 775.
        for char in "aHg&":
            ours = measure(gen, inside, char)
            theirs = measure(inter, {100: 125, 800: 775}[inside], char)
            assert all(abs(a - b) <= 1 for a, b in zip(ours, theirs))
    assert measure(gen, 100, "東") != measure(gen, 400, "東") != measure(gen, 800, "東")


def assert_endpoint_weight_spans(font):
    name = font.getBestCmap()[ord("東")]
    spans = sorted(
        t.axes["wght"]
        for t in font["gvar"].variations[name]
        if set(t.axes) == {"wght"} and any(p is not None for p in t.coordinates[:-4])
    )
    assert spans == [(0, 1, 1)]


@pytest.mark.skipif(not OUTPUT.exists(), reason="Run font.variable_inter first")
def test_endpoint_weight_spans():
    for path in (OUTPUT, OUTPUT.with_suffix(".woff2")):
        with TTFont(path) as font:
            assert_endpoint_weight_spans(font)


@pytest.mark.skipif(not OUTPUT.exists(), reason="Build the Inter grid first")
def test_inter_supports():
    expected = set(noto_positions().values()) - {0}
    with TTFont(OUTPUT) as font:
        assert {v.axes["wght"][1] for v in font["gvar"].variations["A"]
                if "wght" in v.axes} == expected
        regions = font["GDEF"].table.VarStore.VarRegionList.Region
        assert {r.VarRegionAxis[0].PeakCoord for r in regions} - {0} == expected


@pytest.mark.parametrize("path", [MASTER, OUTPUT])
def test_japanese_advances_and_bearings(path):
    if not path.exists() or not MASTER.exists() or not all(p.exists() for *_, p in GRID + direct_grid()):
        pytest.skip("Build static and direct fonts and Japanese master first")
    gen = hb.Font(hb.Face(path.read_bytes()))
    with TTFont(path) as font:
        for n in font.getGlyphOrder():
            assert font["hmtx"][n][1] == getattr(font["glyf"][n], "xMin", 0), n
        with TTFont(MASTER) as master:
            ids = {n: font.getGlyphID(n) for n in master.getGlyphOrder()}
        for family, w, _, ref in GRID:
            gen.set_variations(location(family, w))
            with TTFont(master_path(ref)) as direct, TTFont(ref) as static:
                for n, gid in ids.items():
                    assert gen.get_glyph_h_advance(gid) == direct["hmtx"][n][0], (ref, n)
                    if w in (100, 800):
                        top = getattr(static["glyf"][n], "yMax", 0) + static["vmtx"][n][1]
                        assert gen.get_glyph_v_origin(gid)[1] == top, (ref, n)
                    assert -gen.get_glyph_v_advance(gid) == direct["vmtx"][n][0], (ref, n)
                if path == OUTPUT:
                    for n in set(font.getGlyphOrder()) - ids.keys():
                        advance = gen.get_glyph_h_advance(font.getGlyphID(n))
                        assert abs(advance - direct["hmtx"][n][0]) <= 1, (ref, n)


@pytest.mark.parametrize("size", [14, 32])
def test_adjusted_outlines(size):
    from font.variable_direct import WORK
    from scripts.verify_noto_master import check, within_limits

    if not (MASTER.exists() and OUTPUT.exists() and (WORK / "Thin" / "Noto.ttf").exists()
            and all(p.exists() for *_, p in GRID + direct_grid())):
        pytest.skip("Build direct, adjusted and variable fonts first")
    names = ["uni6771", "uni3042", "uni3001.ss09", "uni2035.orig", "uni30FB",
             "uni30FB.ss09", "Iota", "space"]
    _, results = check((OUTPUT, size, range(100, 801, 100)), names, root=MASTERS)
    for w, result in results.items():
        assert within_limits(size, w, result), (size, w, result)
        assert result["position"] <= 0.5
        assert result["phantom"] == 0


@pytest.mark.parametrize("row", GRID)
def test_inter_knots_match_direct(row):
    from scripts.verify_inter_masters import check

    if not (OUTPUT.exists() and row[-1].exists() and master_path(row[-1]).exists()):
        pytest.skip("Build direct, static and variable fonts first")
    _, _, _, kern, errors, _ = check((OUTPUT, row))
    assert kern == 0
    assert errors["advance"][2][0] == 0
    assert errors["direct"][2][0] == 0


@pytest.mark.skipif(not (DEST / "vf.css").exists(), reason="Run webfont.variable first")
def test_css_kana_coverage():
    ranges = [parse_range(line.split("unicode-range:")[1].split(";")[0])
              for line in (DEST / "vf.css").read_text().splitlines()]
    owner = {cp: points for points in ranges for cp in points}
    with TTFont(MICRO) as font:
        pairs = kana_pairs(font)
    assert len(pairs) == 82 and sum(cp is not None for cp in pairs.values()) == 58
    for (base, mark), cp in pairs.items():
        assert mark in owner[base], (base, mark)
        if cp is not None:
            assert cp in owner[base], (base, cp)


@pytest.mark.skipif(not (DEST / "vf.css").exists(), reason="Run webfont.variable first")
def test_variable_webfont_output():
    from scripts.verify_subsets import check_marks, cluster, vertical

    original = TTFont(MICRO)
    source = hb.Font(hb.Face(MICRO.read_bytes()))
    spacing = spacing_codepoints(original)
    rules = plan(set(original.getBestCmap()), kana_pairs(original), spacing)
    css = (DEST / "vf.css").read_text().splitlines()
    assert len(css) == len(rules) == 132
    assert json.loads((DEST / "subsets.json").read_text()) == [
        {"index": i, "unicodeRange": text, "codepoints": len(points)}
        for i, (text, points) in enumerate(rules)
    ]
    winner = {cp: i for i, (_, points) in enumerate(rules) for cp in points}
    assert set(map(ord, "、。（）「」・　：；")) <= spacing
    owner = winner[ord("。")]
    assert spacing <= rules[owner][1]
    assert {winner[ord(c)] for c in "、。（）「」・　：；"} == {owner}
    assert winner[ord("“")] == winner[ord("A")]
    for i, (text, points) in enumerate(rules):
        assert f"unicode-range:{text};" in css[i]
        assert "font-weight:100 800;" in css[i]
        with TTFont(DEST / f"{i:03}.woff2") as t:
            check_marks(t, points)
            assert t["name"].getDebugName(25) == "GenInterfaceJPVariable"
            assert t.reader["fvar"] == original.reader["fvar"]
            for instance in t["fvar"].instances:
                name_id = instance.subfamilyNameID
                assert t["name"].getDebugName(name_id) == original["name"].getDebugName(name_id)
            assert points <= set(t.getBestCmap())
            if ord("東") in points:
                assert_endpoint_weight_spans(t)
            assert {"vhea", "vmtx", "VVAR", "BASE"} <= set(t.keys())
            assert t["post"].formatType == 2
            assert t["avar"].segments == original["avar"].segments
            marks = points & {0x302A, 0x302B, 0x302C, 0x302D, 0x3099, 0x309A}
            checks = {53: "ㇷ゚", 119: "か゚", 123: "x̄"}
            if marks or i in checks:
                data = BytesIO()
                t.flavor = None
                t.save(data)
                part = hb.Font(hb.Face(data.getvalue()))
                if i in checks:
                    seq = tuple(map(ord, checks[i]))
                    for direction in ("ltr", "ttb"):
                        assert cluster(part, seq, direction) == cluster(source, seq, direction)
                if i == 123:
                    from scripts.verify_inter_masters import kern
                    for size in (8, 14, 32):
                        for weight in range(100, 801, 100):
                            for font in (source, part):
                                font.set_variations({"wght": weight, "opsz": size})
                            expected = kern(source)
                            assert any(expected) and kern(part) == expected
                for cp in marks:
                    assert vertical(part, cp) == vertical(source, cp)


@pytest.mark.skipif(not MASTER.exists(), reason="Build adjusted Noto first")
def test_no_optical_weight_outline_cross_terms():
    with TTFont(MASTER) as font:
        for n, variations in font["gvar"].variations.items():
            for term in variations:
                if "opsz" not in term.axes:
                    continue
                explicit = {p for p in term.coordinates[:-4] if p is not None}
                if "wght" in term.axes:
                    assert not explicit, n
                else:
                    assert len(explicit) <= 1, n


@pytest.mark.parametrize("row", GRID)
def test_static_equivalence(row):
    from font.build import DIST_TTF, _project_version

    path = row[-1]
    baseline = "0.8.1"
    old = path.parents[3] / f"dist-baseline/ttf-{baseline}" / path.relative_to(DIST_TTF)
    if not (path.exists() and old.exists() and MASTER.exists()):
        pytest.skip("Build static fonts and save the previous release first")
    with TTFont(old) as a, TTFont(path) as b, TTFont(MASTER) as master:
        assert a.getGlyphOrder() == b.getGlyphOrder()
        for tag in ("BASE", "cmap"):
            assert a.reader[tag] == b.reader[tag]
        # Expect only the new version and the corrected Noto attribution.
        version = _project_version()
        for record in a["name"].names:
            if record.nameID in (3, 5):
                record.string = record.toUnicode().replace(baseline, version, 1)
            elif record.nameID == 10:
                record.string = record.toUnicode().replace("Noto Sans JP Thin", "Noto Sans JP", 1)
        assert b["name"].getDebugName(10).startswith("Based on Noto Sans JP by ")
        assert a["name"].compile(a) == b.reader["name"]
        # Baker combines feature references but preserves the original lookups.
        for tag in ("GSUB", "GPOS"):
            assert a[tag].table.LookupList == b[tag].table.LookupList
        assert all(a["hmtx"][n][0] == b["hmtx"][n][0] for n in a.getGlyphOrder())
        for n in master.getGlyphOrder():
            assert a["vmtx"][n][0] == b["vmtx"][n][0]
        # Only Normal previously added vertical tracking to eight Inter glyphs.
        inter = set(a.getGlyphOrder()) - set(master.getGlyphOrder())
        changes = [(a["vmtx"][n][0], b["vmtx"][n][0]) for n in inter
                   if a["vmtx"][n][0] != b["vmtx"][n][0]]
        assert changes == ([(2066, 2048)] * 8 if row[0]["interOpsz"] == 14 else [])
        for n in inter:
            assert a["glyf"][n].getCoordinates(a["glyf"]) == b["glyf"][n].getCoordinates(b["glyf"])


@pytest.mark.parametrize("path", [OUTPUT, PUNCTUATION_VF, MICRO])
def test_axis_metadata(path):
    if not path.exists():
        pytest.skip("Build variable fonts first")
    with TTFont(path) as font:
        expected = ["wght", "opsz"]
        if path != OUTPUT:
            expected.append("PNWD")
        axes = font["fvar"].axes
        records = font["STAT"].table.DesignAxisRecord.Axis
        assert [a.axisTag for a in axes] == expected
        assert [r.AxisTag for r in records] == expected
        assert list(font["avar"].segments) == expected
        defaults = {axis.axisTag: axis.defaultValue for axis in axes}
        assert defaults["wght"] == 100
        assert font["name"].getDebugName(4) == "Gen Interface JP Variable Thin"
        for instance in font["fvar"].instances:
            if instance.coordinates != defaults:
                assert 256 <= instance.subfamilyNameID <= 32767
        if path != OUTPUT:
            assert (axes[-1].minValue, axes[-1].defaultValue, axes[-1].maxValue) == (50, 83, 100)
        names = [("Weight", "太さ"), ("Optical size", "オプティカルサイズ"), ("Punctuation Width", "約物幅")]
        for axis, record, (english, japanese) in zip(axes, records, names):
            for name_id in (axis.axisNameID, record.AxisNameID):
                assert str(font["name"].getName(name_id, 3, 1, 0x409)) == english
                assert str(font["name"].getName(name_id, 3, 1, 0x411)) == japanese


@pytest.mark.parametrize("path", [OUTPUT, PUNCTUATION_VF, MICRO])
def test_merged_layout(path):
    reference = GRID[0][-1]
    if not (path.exists() and reference.exists()):
        pytest.skip("Build static and variable fonts first")
    with TTFont(reference) as static, TTFont(path) as font:
        for face in (static, font):
            tags = {r.FeatureTag for r in face["GPOS"].table.FeatureList.FeatureRecord}
            contextual = {"chws", "vchw"}
            if "fvar" in face and any(axis.axisTag == PUNCTUATION_AXIS for axis in face["fvar"].axes):
                assert contextual <= tags
            else:
                assert contextual.isdisjoint(tags)
        gdef = font["GDEF"].table
        assert gdef.VarStore.VarRegionList.RegionAxisCount == len(font["fvar"].axes)
        assert list(gdef.GlyphClassDef.classDefs.values()).count(3) == 149
        assert gdef.MarkGlyphSetsDef.MarkSetCount == 2
        for field in ("GlyphClassDef", "MarkAttachClassDef", "MarkGlyphSetsDef"):
            assert getattr(gdef, field) == getattr(static["GDEF"].table, field)
        for tag in ("GSUB", "GPOS"):
            table = font[tag].table
            features = table.FeatureList.FeatureRecord
            for record in table.ScriptList.ScriptRecord:
                script = record.Script
                for lang in [script.DefaultLangSys, *(r.LangSys for r in script.LangSysRecord)]:
                    if lang:
                        tags = [features[i].FeatureTag for i in lang.FeatureIndex]
                        assert len(tags) == len(set(tags)), (tag, record.ScriptTag, tags)
