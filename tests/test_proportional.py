"""Unit tests for the in-house proportional-baking logic in font/proportional.py.

Covers palt extraction, glyph translation, GPOS feature removal, and the
``make_proportional`` integration that ties them together.
"""

import copy
import io

import pytest

from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import otTables
from fontTools.ttLib.tables._g_l_y_f import USE_MY_METRICS

from font.proportional import (
    PROP_FEATURES,
    _install_ss09_punctuation_feature,
    _install_vhal_feature,
    _read_palt,
    _remove_prop_features,
    _shift_glyph_x,
    make_proportional,
)


def _feature_record(font, table_tag: str, feature_tag: str):
    table = font[table_tag].table
    for index, record in enumerate(table.FeatureList.FeatureRecord):
        if record.FeatureTag == feature_tag:
            return index, record
    raise AssertionError(f"{feature_tag} not found in {table_tag}")


def _install_layout_table(
    font,
    table_tag: str,
    feature_tag: str,
    lookup_type: int,
    subtables: list,
    req_feature_index: int = 0xFFFF,
) -> None:
    """Replace ``table_tag`` with a DFLT script → one feature → one lookup per subtable."""
    table = newTable(table_tag)
    font[table_tag] = table
    table.table = getattr(otTables, table_tag)()
    table.table.Version = 0x00010000

    langsys = otTables.LangSys()
    langsys.LookupOrder = None
    langsys.ReqFeatureIndex = req_feature_index
    langsys.FeatureIndex = [0]
    langsys.FeatureCount = 1

    script = otTables.Script()
    script.DefaultLangSys = langsys
    script.LangSysRecord = []
    script.LangSysCount = 0

    script_record = otTables.ScriptRecord()
    script_record.ScriptTag = "DFLT"
    script_record.Script = script

    table.table.ScriptList = otTables.ScriptList()
    table.table.ScriptList.ScriptRecord = [script_record]
    table.table.ScriptList.ScriptCount = 1

    lookups = []
    for subtable in subtables:
        lookup = otTables.Lookup()
        lookup.LookupType = lookup_type
        lookup.LookupFlag = 0
        lookup.SubTable = [subtable]
        lookup.SubTableCount = 1
        lookups.append(lookup)
    table.table.LookupList = otTables.LookupList()
    table.table.LookupList.Lookup = lookups
    table.table.LookupList.LookupCount = len(lookups)

    feature = otTables.Feature()
    feature.FeatureParams = None
    feature.LookupListIndex = list(range(len(lookups)))
    feature.LookupCount = len(lookups)

    feature_record = otTables.FeatureRecord()
    feature_record.FeatureTag = feature_tag
    feature_record.Feature = feature

    table.table.FeatureList = otTables.FeatureList()
    table.table.FeatureList.FeatureRecord = [feature_record]
    table.table.FeatureList.FeatureCount = 1


def _install_synthetic_pairpos_kern(
    font,
    first_glyph: str,
    second_glyph: str,
    x_advance: int,
) -> None:
    value = otTables.ValueRecord()
    value.XAdvance = x_advance

    pair_record = otTables.PairValueRecord()
    pair_record.SecondGlyph = second_glyph
    pair_record.Value1 = value
    pair_record.Value2 = None

    pairset = otTables.PairSet()
    pairset.PairValueRecord = [pair_record]
    pairset.PairValueCount = 1

    subtable = otTables.PairPos()
    subtable.Format = 1
    subtable.Coverage = otTables.Coverage()
    subtable.Coverage.glyphs = [first_glyph]
    subtable.ValueFormat1 = 0x0004
    subtable.ValueFormat2 = 0
    subtable.PairSet = [pairset]
    subtable.PairSetCount = 1

    _install_layout_table(font, "GPOS", "kern", 2, [subtable])


def _install_synthetic_singlepos_feature(
    font,
    feature_tag: str,
    lookup_adjustments: list[dict[str, tuple[int, int]]],
) -> None:
    glyph_order = {glyph_name: i for i, glyph_name in enumerate(font.getGlyphOrder())}
    subtables = []
    for adjustments in lookup_adjustments:
        glyphs = sorted(adjustments, key=glyph_order.__getitem__)
        subtable = otTables.SinglePos()
        subtable.Format = 2
        subtable.Coverage = otTables.Coverage()
        subtable.Coverage.glyphs = glyphs
        subtable.ValueFormat = 0x0005
        subtable.Value = []
        for glyph_name in glyphs:
            value = otTables.ValueRecord()
            value.XPlacement, value.XAdvance = adjustments[glyph_name]
            subtable.Value.append(value)
        subtable.ValueCount = len(subtable.Value)
        subtables.append(subtable)

    _install_layout_table(font, "GPOS", feature_tag, 1, subtables)


def _install_synthetic_gsub_single_subst_feature(
    font,
    feature_tag: str,
    mapping: dict[str, str],
) -> None:
    subtable = otTables.SingleSubst()
    subtable.mapping = mapping
    _install_layout_table(font, "GSUB", feature_tag, 1, [subtable], req_feature_index=0)


# ---------------------------------------------------------------------------
# _read_palt
# ---------------------------------------------------------------------------

class TestReadPalt:
    """GPOS palt extraction."""

    def test_returns_dict_for_noto(self, noto_subset):
        palt = _read_palt(noto_subset)
        assert isinstance(palt, dict)
        # Noto's palt covers a few hundred glyphs in full; even after the
        # subset trims to ~28 glyphs, several palt entries should survive.
        assert len(palt) > 0

    def test_values_are_xplacement_xadvance_pairs(self, noto_subset):
        palt = _read_palt(noto_subset)
        for gname, value in palt.items():
            assert isinstance(value, tuple)
            assert len(value) == 2
            xp, xa = value
            assert isinstance(xp, int)
            assert isinstance(xa, int)

    def test_kana_letters_have_negative_x_advance(self, noto_subset):
        # palt narrows kana — XAdvance should be negative for kana letters
        # that have palt entries.
        palt = _read_palt(noto_subset)
        cmap = noto_subset.getBestCmap()
        kana_glyph = cmap.get(0x3042)  # あ
        if kana_glyph in palt:
            xp, xa = palt[kana_glyph]
            assert xa < 0, f"Expected negative XAdvance for あ, got {xa}"

    def test_empty_when_no_gsub_palt(self, synthetic_ttf):
        # synthetic_ttf has no GPOS at all
        assert _read_palt(synthetic_ttf) == {}

    def test_accumulates_multiple_palt_lookups_for_same_glyph(self, synthetic_ttf):
        _install_synthetic_singlepos_feature(
            synthetic_ttf,
            "palt",
            [
                {"uni3042": (-20, -100), "uni3001": (-10, -500)},
                {"uni3042": (5, 25), "uni3001": (3, 0)},
            ],
        )

        assert _read_palt(synthetic_ttf) == {
            "uni3042": (-15, -75),
            "uni3001": (-7, -500),
        }


# ---------------------------------------------------------------------------
# _shift_glyph_x
# ---------------------------------------------------------------------------

class TestShiftGlyphX:
    """In-place horizontal translation of a TrueType glyph."""

    def test_shifts_simple_glyph_coordinates(self, synthetic_ttf):
        glyph = synthetic_ttf["glyf"]["A"]
        before_xmin = glyph.xMin
        before_xmax = glyph.xMax
        before_coords = [(x, y) for x, y in glyph.coordinates]

        _shift_glyph_x(glyph, 50)

        assert glyph.xMin == before_xmin + 50
        assert glyph.xMax == before_xmax + 50
        for (bx, by), (ax, ay) in zip(before_coords, glyph.coordinates):
            assert ax == bx + 50
            assert ay == by  # y untouched

    def test_negative_shift(self, synthetic_ttf):
        glyph = synthetic_ttf["glyf"]["A"]
        before_xmin = glyph.xMin

        _shift_glyph_x(glyph, -25)

        assert glyph.xMin == before_xmin - 25

    def test_composite_shifts_component_anchor(self, synthetic_ttf):
        glyph = synthetic_ttf["glyf"]["compositeA"]
        before_x = glyph.components[0].x
        # Composite has bbox derived from referenced glyph; capture for
        # the bbox-update assertion below.
        before_xmin = glyph.xMin

        _shift_glyph_x(glyph, 30)

        assert glyph.components[0].x == before_x + 30
        assert glyph.xMin == before_xmin + 30


# ---------------------------------------------------------------------------
# _remove_prop_features
# ---------------------------------------------------------------------------

class TestRemovePropFeatures:
    """Strip palt/vpal/halt/vhal/vkrn from GPOS while keeping horizontal kern."""

    def test_palt_is_removed(self, noto_subset):
        gpos = noto_subset["GPOS"]
        before = {fr.FeatureTag for fr in gpos.table.FeatureList.FeatureRecord}
        assert "palt" in before

        _remove_prop_features(noto_subset)

        after = {fr.FeatureTag for fr in gpos.table.FeatureList.FeatureRecord}
        assert "palt" not in after

    def test_vertical_kerning_is_removed(self, noto_subset):
        gpos = noto_subset["GPOS"]
        before = {fr.FeatureTag for fr in gpos.table.FeatureList.FeatureRecord}
        assert "vkrn" in before

        _remove_prop_features(noto_subset)

        after = {fr.FeatureTag for fr in gpos.table.FeatureList.FeatureRecord}
        assert "vkrn" not in after

    def test_all_prop_features_removed(self, noto_subset):
        _remove_prop_features(noto_subset)
        gpos = noto_subset["GPOS"]
        after = {fr.FeatureTag for fr in gpos.table.FeatureList.FeatureRecord}
        assert not (PROP_FEATURES & after), \
            f"Prop features still present: {PROP_FEATURES & after}"

    def test_keeps_kerning(self, noto_subset):
        gpos = noto_subset["GPOS"]
        had_kern = any(
            fr.FeatureTag == "kern"
            for fr in gpos.table.FeatureList.FeatureRecord
        )

        _remove_prop_features(noto_subset)

        if had_kern:
            after = {fr.FeatureTag for fr in gpos.table.FeatureList.FeatureRecord}
            assert "kern" in after

    def test_langsys_indices_remain_valid(self, noto_subset):
        # After removal, every FeatureIndex referenced from a LangSys
        # must still point to a real FeatureRecord.
        _remove_prop_features(noto_subset)
        gpos = noto_subset["GPOS"]
        n_features = len(gpos.table.FeatureList.FeatureRecord)
        if not gpos.table.ScriptList:
            return
        for sr in gpos.table.ScriptList.ScriptRecord:
            script = sr.Script
            for langsys in [script.DefaultLangSys] + [
                lsr.LangSys for lsr in (script.LangSysRecord or [])
            ]:
                if langsys is None:
                    continue
                for idx in langsys.FeatureIndex:
                    assert 0 <= idx < n_features, \
                        f"Stale FeatureIndex {idx} (n_features={n_features})"

    def test_unreferenced_lookups_are_pruned(self, noto_subset):
        _remove_prop_features(noto_subset)
        gpos = noto_subset["GPOS"]
        if not gpos.table.LookupList or not gpos.table.FeatureList:
            return

        n_lookups = gpos.table.LookupList.LookupCount
        used = set()
        for feature_record in gpos.table.FeatureList.FeatureRecord:
            used.update(feature_record.Feature.LookupListIndex or [])

        assert used == set(range(n_lookups))

    def test_no_op_when_no_prop_features(self, synthetic_ttf):
        # Synthetic font has no GPOS at all — should not raise.
        _remove_prop_features(synthetic_ttf)


# ---------------------------------------------------------------------------
# ss09 punctuation feature
# ---------------------------------------------------------------------------

class TestInstallSS09Punctuation:
    """GSUB ss09 construction for optional yakumono spacing."""

    def test_installs_ss09_alternates_and_feature_name(self, synthetic_ttf):
        _install_synthetic_pairpos_kern(
            synthetic_ttf,
            "uni3042",
            "uni3001",
            -80,
        )
        before_order = list(synthetic_ttf.getGlyphOrder())

        _install_ss09_punctuation_feature(
            synthetic_ttf,
            {"uni3001": (-25, -100)},
        )

        assert synthetic_ttf.getGlyphOrder() == before_order + ["uni3001.ss09"]
        feature_index, record = _feature_record(synthetic_ttf, "GSUB", "ss09")
        assert feature_index >= 0
        ui_name_id = record.Feature.FeatureParams.UINameID
        names = {
            name.toUnicode()
            for name in synthetic_ttf["name"].names
            if name.nameID == ui_name_id
        }
        assert "約物半角" in names
        assert _feature_record(synthetic_ttf, "GPOS", "kern")

    def test_ss09_ui_name_is_windows_only(self, synthetic_ttf):
        # ofl-font-baker 0.4.8+ strips all Macintosh name records from
        # merged output; the post-merge ss09 label must not reintroduce
        # platformID 1 records while keeping the en/ja Windows labels.
        _install_ss09_punctuation_feature(
            synthetic_ttf,
            {"uni3001": (-25, -100)},
        )

        _, record = _feature_record(synthetic_ttf, "GSUB", "ss09")
        ui_name_id = record.Feature.FeatureParams.UINameID
        ui_records = [
            name for name in synthetic_ttf["name"].names
            if name.nameID == ui_name_id
        ]
        assert ui_records, "ss09 UI name records missing"
        assert all(name.platformID == 3 for name in ui_records)
        langs = {
            (name.langID, name.toUnicode()) for name in ui_records
        }
        assert (0x409, "Half-width punctuation") in langs
        assert (0x411, "約物半角") in langs

    def test_installs_ss09_alternates_with_vmtx_metrics(self, synthetic_ttf):
        vmtx = newTable("vmtx")
        vmtx.metrics = {
            glyph_name: (1000, 0)
            for glyph_name in synthetic_ttf.getGlyphOrder()
        }
        synthetic_ttf["vmtx"] = vmtx

        _install_ss09_punctuation_feature(
            synthetic_ttf,
            {"uni3001": (-25, -100)},
        )

        assert synthetic_ttf["vmtx"].metrics["uni3001.ss09"] == (
            1000,
            0,
        )
        assert len(synthetic_ttf["vmtx"].metrics) == len(
            synthetic_ttf.getGlyphOrder()
        )

    def test_ss09_preserves_matching_horizontal_origins_without_vmtx(self, synthetic_ttf):
        font = synthetic_ttf
        glyph = font["glyf"]["compositeA"]
        component = glyph.components[0]
        component.flags |= USE_MY_METRICS
        # The component is translated 100 units to the right.
        font["hmtx"]["compositeA"] = (500, 150)

        _install_ss09_punctuation_feature(font, {"compositeA": (0, -100)})

        assert component.flags & USE_MY_METRICS
        alternate = font["glyf"]["compositeA.ss09"]
        assert not alternate.components[0].flags & USE_MY_METRICS

    def test_harfbuzz_vertical_ss09_matches_vhal_on_composite(self, synthetic_ttf):
        hb = pytest.importorskip("uharfbuzz")
        font = synthetic_ttf
        font["glyf"]["compositeA"].components[0].flags |= USE_MY_METRICS
        font["hmtx"]["compositeA"] = (500, 150)
        builder = FontBuilder(font=font)
        builder.setupCharacterMap({0x3001: "compositeA"})
        builder.setupVerticalMetrics({name: (1000, 100) for name in font.getGlyphOrder()})
        builder.setupVerticalHeader(ascent=800, descent=-200)
        _install_synthetic_pairpos_kern(font, "A", "A", -80)  # Seed GPOS for vhal.
        adjustments = {"compositeA": (50, -100)}
        _install_ss09_punctuation_feature(font, {}, adjustments)
        _install_vhal_feature(font, adjustments)

        buffer = io.BytesIO()
        font.save(buffer)
        hb_font = hb.Font(hb.Face(buffer.getvalue()))

        def shape(feature, expected):
            buf = hb.Buffer()
            buf.add_str("、")
            buf.direction = "ttb"
            buf.script = "kana"
            buf.language = "ja"
            hb.shape(hb_font, buf, {feature: 1})
            assert [font.getGlyphName(i.codepoint) for i in buf.glyph_infos] == [expected]
            (pos,) = buf.glyph_positions
            return pos.x_advance, pos.y_advance, pos.x_offset, pos.y_offset

        assert shape("ss09", "compositeA.ss09") == shape("vhal", "compositeA")

    def test_ss09_leaves_unrelated_composite_alone(self, synthetic_ttf):
        font = synthetic_ttf
        component = font["glyf"]["compositeA"].components[0]
        component.flags |= USE_MY_METRICS
        font["vmtx"] = newTable("vmtx")
        font["vmtx"].metrics = {"A": (1000, 100), "compositeA": (900, 50)}

        _install_ss09_punctuation_feature(font, {}, {"A": (50, -100)})

        assert component.flags & USE_MY_METRICS

    def test_installs_vertical_ss09_alternates_with_vmtx_delta(self, synthetic_ttf):
        glyph_order = [*synthetic_ttf.getGlyphOrder(), "uniFE11"]
        synthetic_ttf.setGlyphOrder(glyph_order)
        synthetic_ttf["glyf"]["uniFE11"] = copy.deepcopy(
            synthetic_ttf["glyf"]["uni3001"]
        )
        synthetic_ttf["hmtx"].metrics["uniFE11"] = synthetic_ttf["hmtx"]["uni3001"]
        vmtx = newTable("vmtx")
        vmtx.metrics = {
            glyph_name: (1000, 100)
            for glyph_name in synthetic_ttf.getGlyphOrder()
        }
        synthetic_ttf["vmtx"] = vmtx

        component = synthetic_ttf["glyf"]["compositeA"].components[0]
        component.flags |= USE_MY_METRICS
        synthetic_ttf["hmtx"]["compositeA"] = (500, 150)
        vmtx["A"] = (1000, 200)
        _install_ss09_punctuation_feature(
            synthetic_ttf,
            {},
            {"uniFE11": (250, -500), "compositeA": (50, -100)},
        )

        assert not component.flags & USE_MY_METRICS
        alternate = synthetic_ttf["glyf"]["compositeA.ss09"]
        assert not alternate.components[0].flags & USE_MY_METRICS
        assert vmtx["compositeA.ss09"] == (900, 50)
        assert synthetic_ttf["hmtx"].metrics["uniFE11.ss09"] == (
            synthetic_ttf["hmtx"].metrics["uniFE11"]
        )
        assert synthetic_ttf["vmtx"].metrics["uniFE11.ss09"] == (
            500,
            -150,
        )
        feature_index, _record = _feature_record(synthetic_ttf, "GSUB", "ss09")
        lookup_index = synthetic_ttf["GSUB"].table.FeatureList.FeatureRecord[
            feature_index
        ].Feature.LookupListIndex[0]
        lookup = synthetic_ttf["GSUB"].table.LookupList.Lookup[lookup_index]
        assert lookup.SubTable[0].mapping["uniFE11"] == "uniFE11.ss09"

    def test_vertical_text_ignores_horizontal_ss09_without_vertical_adjustments(
        self,
        synthetic_ttf,
    ):
        hb = pytest.importorskip("uharfbuzz")
        glyph_order = [*synthetic_ttf.getGlyphOrder(), "uniFE11"]
        synthetic_ttf.setGlyphOrder(glyph_order)
        synthetic_ttf["glyf"]["uniFE11"] = copy.deepcopy(
            synthetic_ttf["glyf"]["uni3001"]
        )
        synthetic_ttf["hmtx"].metrics["uniFE11"] = synthetic_ttf["hmtx"]["uni3001"]
        vmtx = newTable("vmtx")
        vmtx.metrics = {
            glyph_name: (1000, 100)
            for glyph_name in synthetic_ttf.getGlyphOrder()
        }
        synthetic_ttf["vmtx"] = vmtx
        _install_synthetic_gsub_single_subst_feature(
            synthetic_ttf,
            "vert",
            {"uni3001": "uniFE11"},
        )

        _install_ss09_punctuation_feature(
            synthetic_ttf,
            {"uni3001": (0, -100)},
        )

        buffer = io.BytesIO()
        synthetic_ttf.save(buffer)
        font_data = buffer.getvalue()
        glyph_order = synthetic_ttf.getGlyphOrder()
        face = hb.Face(font_data)
        hb_font = hb.Font(face)
        hb_buffer = hb.Buffer()
        hb_buffer.add_str("、")
        hb_buffer.direction = "ttb"
        hb_buffer.script = "kana"
        hb_buffer.language = "ja"
        hb.shape(hb_font, hb_buffer, {"ss09": 1})

        assert [
            glyph_order[info.codepoint]
            for info in hb_buffer.glyph_infos
        ] == ["uniFE11"]

    def test_harfbuzz_uses_ss09_only_when_feature_is_enabled(self, synthetic_ttf):
        hb = pytest.importorskip("uharfbuzz")
        _install_synthetic_pairpos_kern(
            synthetic_ttf,
            "uni3042",
            "uni3001",
            -80,
        )
        _install_ss09_punctuation_feature(
            synthetic_ttf,
            {"uni3001": (-25, -100)},
        )
        buffer = io.BytesIO()
        synthetic_ttf.save(buffer)
        font_data = buffer.getvalue()
        glyph_order = synthetic_ttf.getGlyphOrder()

        def shape(features):
            face = hb.Face(font_data)
            hb_font = hb.Font(face)
            hb_buffer = hb.Buffer()
            hb_buffer.add_str("、")
            hb_buffer.guess_segment_properties()
            hb.shape(hb_font, hb_buffer, features)
            return [
                (glyph_order[info.codepoint], pos.x_advance, pos.x_offset)
                for info, pos in zip(hb_buffer.glyph_infos, hb_buffer.glyph_positions)
            ]

        assert shape({}) == [("uni3001", 1000, 0)]
        assert shape({"kern": 1}) == [("uni3001", 1000, 0)]
        assert shape({"ss09": 1}) == [("uni3001.ss09", 900, 0)]
        assert shape({"kern": 1, "ss09": 1}) == [("uni3001.ss09", 900, 0)]

    def test_harfbuzz_applies_ss09_and_kern_together(self, synthetic_ttf):
        hb = pytest.importorskip("uharfbuzz")
        _install_synthetic_pairpos_kern(
            synthetic_ttf,
            "uni3042",
            "uni3001",
            -80,
        )
        _install_ss09_punctuation_feature(
            synthetic_ttf,
            {"uni3001": (0, -100)},
        )
        buffer = io.BytesIO()
        synthetic_ttf.save(buffer)
        font_data = buffer.getvalue()
        glyph_order = synthetic_ttf.getGlyphOrder()

        def shape(features):
            face = hb.Face(font_data)
            hb_font = hb.Font(face)
            hb_buffer = hb.Buffer()
            hb_buffer.add_str("あ、")
            hb_buffer.guess_segment_properties()
            hb.shape(hb_font, hb_buffer, features)
            return [
                (glyph_order[info.codepoint], pos.x_advance)
                for info, pos in zip(hb_buffer.glyph_infos, hb_buffer.glyph_positions)
            ]

        assert shape({"kern": 1}) == [("uni3042", 920), ("uni3001", 1000)]
        assert shape({"ss09": 1, "kern": 0}) == [
            ("uni3042", 1000),
            ("uni3001.ss09", 900),
        ]
        assert shape({"kern": 1, "ss09": 1}) == [
            ("uni3042", 920),
            ("uni3001.ss09", 900),
        ]

    def test_sorts_gsub_features_and_remaps_langsys(self, synthetic_ttf):
        hb = pytest.importorskip("uharfbuzz")
        _install_synthetic_gsub_single_subst_feature(
            synthetic_ttf,
            "zero",
            {"A": "A"},
        )

        _install_ss09_punctuation_feature(
            synthetic_ttf,
            {"uni3001": (0, -100)},
        )

        gsub = synthetic_ttf["GSUB"].table
        tags = [
            record.FeatureTag
            for record in gsub.FeatureList.FeatureRecord
        ]
        assert tags == sorted(tags)
        assert tags == ["ss09", "zero"]

        for script_record in gsub.ScriptList.ScriptRecord:
            script = script_record.Script
            langsystems = []
            if script.DefaultLangSys:
                langsystems.append(script.DefaultLangSys)
            langsystems.extend(
                langsys_record.LangSys
                for langsys_record in script.LangSysRecord or []
            )

            for langsys in langsystems:
                referenced_tags = {
                    gsub.FeatureList.FeatureRecord[index].FeatureTag
                    for index in langsys.FeatureIndex
                }
                assert referenced_tags == {"ss09", "zero"}
                assert gsub.FeatureList.FeatureRecord[
                    langsys.ReqFeatureIndex
                ].FeatureTag == "zero"

        buffer = io.BytesIO()
        synthetic_ttf.save(buffer)
        font_data = buffer.getvalue()
        glyph_order = synthetic_ttf.getGlyphOrder()
        face = hb.Face(font_data)
        hb_font = hb.Font(face)
        hb_buffer = hb.Buffer()
        hb_buffer.add_str("、")
        hb_buffer.guess_segment_properties()
        hb.shape(hb_font, hb_buffer, {"ss09": 1})

        assert [
            (glyph_order[info.codepoint], pos.x_advance)
            for info, pos in zip(hb_buffer.glyph_infos, hb_buffer.glyph_positions)
        ] == [("uni3001.ss09", 900)]


# ---------------------------------------------------------------------------
# make_proportional
# ---------------------------------------------------------------------------

class TestMakeProportional:
    """End-to-end: bake palt → hmtx, optionally keep runtime palt."""

    def test_advance_narrows_for_palt_glyph(self, noto_subset):
        cmap = noto_subset.getBestCmap()
        kana_glyph = cmap.get(0x3042)  # あ
        palt = _read_palt(noto_subset)
        if kana_glyph not in palt:
            pytest.skip("subset palt does not cover U+3042")

        before_aw = noto_subset["hmtx"][kana_glyph][0]
        xp, xa = palt[kana_glyph]

        make_proportional(noto_subset)

        after_aw = noto_subset["hmtx"][kana_glyph][0]
        assert after_aw == before_aw + xa

    def test_strips_prop_features_after_baking(self, noto_subset):
        make_proportional(noto_subset)
        gpos = noto_subset["GPOS"]
        if gpos and gpos.table and gpos.table.FeatureList:
            tags = {fr.FeatureTag for fr in gpos.table.FeatureList.FeatureRecord}
            assert not (PROP_FEATURES & tags)

    def test_reduced_palt_bakes_only_the_base_fraction(self, noto_subset):
        cmap = noto_subset.getBestCmap()
        punct_glyph = cmap.get(0x3001)  # 、
        baked_glyph = cmap.get(0x3042)  # あ
        palt = _read_palt(noto_subset)
        if punct_glyph not in palt or baked_glyph not in palt:
            pytest.skip("subset palt does not cover U+3001 / U+3042")

        before_aw, before_lsb = noto_subset["hmtx"][punct_glyph]
        points = noto_subset["glyf"][punct_glyph].coordinates.copy()
        before_baked_aw = noto_subset["hmtx"][baked_glyph][0]
        x_placement, x_advance = palt[punct_glyph]

        make_proportional(
            noto_subset,
            reduced_palt={punct_glyph},
            reduced_palt_scale=0.34,
        )

        assert noto_subset["glyf"][punct_glyph].coordinates == points
        assert noto_subset["hmtx"][punct_glyph] == (
            before_aw + round(x_advance * 0.34),
            before_lsb + round(x_placement * 0.34),
        )
        assert noto_subset["hmtx"][baked_glyph][0] == before_baked_aw + palt[baked_glyph][1]
        # The residual is installed later as ss09, never as live palt.
        assert _read_palt(noto_subset) == {}

    def test_palt_override_takes_precedence(self, noto_subset):
        cmap = noto_subset.getBestCmap()
        kana_glyph = cmap.get(0x3042)  # あ
        before_aw, before_lsb = noto_subset["hmtx"][kana_glyph]

        # Synthetic override: shrink advance by 100, no x_placement shift.
        make_proportional(
            noto_subset,
            palt_override={kana_glyph: (0, -100)},
        )

        after_aw = noto_subset["hmtx"][kana_glyph][0]
        assert after_aw == before_aw - 100

    def test_non_palt_glyph_keeps_metrics(self, noto_subset):
        palt = _read_palt(noto_subset)
        cmap = noto_subset.getBestCmap()
        candidate = None
        for cp in (0x0041, 0x0061, 0x4E00):  # A, a, 一
            gname = cmap.get(cp)
            if gname and gname not in palt:
                candidate = gname
                break
        if candidate is None:
            pytest.skip("no non-palt glyph available")

        before = noto_subset["hmtx"][candidate]

        make_proportional(noto_subset)

        assert noto_subset["hmtx"][candidate] == before

    def test_rejects_cff_font(self):
        # The pipeline only knows how to mutate glyf — CFF outlines should
        # fail loudly rather than silently produce an inconsistent font.
        empty = TTFont()  # has no glyf
        with pytest.raises(ValueError, match="TrueType-outline"):
            make_proportional(empty)

    def test_no_op_for_glyph_not_in_hmtx(self, noto_subset):
        # palt entries pointing to glyphs that aren't in hmtx (e.g. dropped
        # by subsetting) should be silently ignored, not raise.
        before_count = len(noto_subset["hmtx"].metrics)
        make_proportional(
            noto_subset,
            palt_override={"nonexistent_glyph_name": (-50, -100)},
        )
        # No new hmtx entries should be invented.
        assert len(noto_subset["hmtx"].metrics) == before_count
