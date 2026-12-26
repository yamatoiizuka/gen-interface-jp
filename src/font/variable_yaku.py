"""Add an optional punctuation spacing axis to the Inter VF."""

from copy import deepcopy

from fontTools.pens.boundsPen import ControlBoundsPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._f_v_a_r import Axis
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.otlLib.builder import buildLookup, buildSinglePos, buildValue
from fontTools.varLib.builder import (buildVarData, buildVarDevTable, buildVarRegion,
                                      buildVarRegionAxis)

from .build import PALT_FEATURE_CHARS, RUNTIME_PALT_BASE_SCALE
from .proportional import _clear_conflicting_metrics, _scale_position_adjustment
from .variable import encode
from .noto_master import STORES
from .variable_inter import OUTPUT as SOURCE

OUTPUT = SOURCE.parent.parent / "yaku" / SOURCE.name
DEFAULT = round(100 - 50 * RUNTIME_PALT_BASE_SCALE)
# Fullwidth symbols outside the half-em punctuation group keep Gen spacing.
PUNCTUATION = tuple(c for c in PALT_FEATURE_CHARS if c not in "〒＃＄＆＊￥")
LOW = (-1, -1, 0)
HIGH = (0, 1, 1)


def substitution_tables(font, tags):
    gsub = font["GSUB"].table
    for record in gsub.FeatureList.FeatureRecord:
        if record.FeatureTag in tags:
            for index in record.Feature.LookupListIndex:
                for table in gsub.LookupList.Lookup[index].SubTable:
                    yield getattr(table, "ExtSubTable", table).mapping


def alternates(font):
    return {base: target for mapping in substitution_tables(font, {"ss09"})
            for base, target in mapping.items()}


def add_axis(font):
    # Resolve lazy tuples and stores while the file still has two axes.
    for tag in (*STORES, "avar", "STAT"):
        font[tag]
    for name in font.getGlyphOrder():
        font["gvar"].variations[name]
    axis = Axis()
    axis.axisTag = "YAKU"
    axis.axisNameID = font["name"].addName("Punctuation Width", platforms=[(3, 1, 0x409)])
    axis.minValue, axis.defaultValue, axis.maxValue = 50, DEFAULT, 100
    fvar = font["fvar"]
    fvar.axes.append(axis)
    for instance in fvar.instances:
        instance.coordinates["YAKU"] = DEFAULT
    font["avar"].segments["YAKU"] = {-1: -1, 0: 0, 1: 1}
    stat = font["STAT"].table
    record = ot.AxisRecord()
    record.AxisTag, record.AxisNameID = axis.axisTag, axis.axisNameID
    record.AxisOrdering = stat.DesignAxisCount
    stat.DesignAxisRecord.Axis.append(record)
    stat.DesignAxisCount += 1
    for tag in STORES:
        regions = font[tag].table.VarStore.VarRegionList
        for region in regions.Region:
            region.VarRegionAxis.append(buildVarRegionAxis((0, 0, 0)))
        regions.RegionAxisCount += 1


def position_values(font, tag):
    gpos = font["GPOS"].table
    index, = {i for r in gpos.FeatureList.FeatureRecord if r.FeatureTag == tag
              for i in r.Feature.LookupListIndex}
    lookup = gpos.LookupList.Lookup[index]
    values = {}
    for table in lookup.SubTable:
        table = getattr(table, "ExtSubTable", table)
        for i, name in enumerate(table.Coverage.glyphs):
            values[name] = table.Value if table.Format == 1 else table.Value[i]
    return lookup, values


def vary_halt(font, supports, moves):
    """Cancel phantom moves under halt, so it yields the same half-width form.

    moves maps a glyph to one (left phantom dx, advance dw) pair per support.
    """
    lookup, values = position_values(font, "halt")
    store = font["GDEF"].table.VarStore
    regions = store.VarRegionList
    tags = [a.axisTag for a in font["fvar"].axes]
    start = len(regions.Region)
    regions.Region.extend(buildVarRegion(support, tags) for support in supports)
    regions.RegionCount = len(regions.Region)
    added = list(range(start, regions.RegionCount))
    fields = (("XPlacement", "XPlaDevice", 1), ("XAdvance", "XAdvDevice", -1))
    if not any(hasattr(values[name], device) for name in moves for _, device, _ in fields):
        # First pass. Give every glyph its own record and device pair.
        outer = len(store.VarData)
        rows = []
        for name, pairs in moves.items():
            old = values[name]
            record = {}
            for i, (field, device, sign) in enumerate(fields):
                record[field] = getattr(old, field, 0)
                record[device] = buildVarDevTable((outer << 16) | len(rows))
                rows.append([sign * pair[i] for pair in pairs])
            values[name] = buildValue(record)
        store.VarData.append(buildVarData(added, rows, optimize=False))
        store.VarDataCount = len(store.VarData)
        if lookup.LookupType != 1:
            raise ValueError("Expected a plain single adjustment lookup for halt")
        lookup.SubTable = buildSinglePos(values, font.getReverseGlyphMap())
        lookup.SubTableCount = len(lookup.SubTable)
        return
    # Later passes extend the rows of the existing devices in place.
    outer, = {getattr(values[name], device).StartSize
              for name in moves for _, device, _ in fields}
    data = store.VarData[outer]
    rows = [row + [0] * len(added) for row in data.Item]
    for name, pairs in moves.items():
        for i, (_, device, sign) in enumerate(fields):
            row = rows[getattr(values[name], device).EndSize]
            row[-len(added):] = [sign * pair[i] for pair in pairs]
    store.VarData[outer] = buildVarData(data.VarRegionIndex + added, rows, optimize=False)


def optical_only(regions, data):
    """HVAR region indices depend on the order in which stores are built."""
    return len(data.VarRegionIndex) == 1 and [
        a.PeakCoord for a in regions.Region[data.VarRegionIndex[0]].VarRegionAxis
    ] == [0, 1, 0]


def spacing_deltas(default, half, full):
    """YAKU endpoint deltas from the baked default. Common tracking cancels."""
    return half - default, full - default


def add_spacing(font):
    add_axis(font)
    cmap = font.getBestCmap()
    metrics = font["hmtx"].metrics
    ss09 = alternates(font)
    em = font["head"].unitsPerEm
    hvar = font["HVAR"].table
    store = hvar.VarStore
    regions = store.VarRegionList
    # Keep the current opsz spacing at the default. Cancel it progressively
    # towards both endpoints so half and full remain fixed across opsz.
    supports = [{"opsz": HIGH}, {"YAKU": LOW}, {"YAKU": HIGH},
                {"opsz": HIGH, "YAKU": LOW}, {"opsz": HIGH, "YAKU": HIGH}]
    start = len(regions.Region)
    for support in supports:
        regions.Region.append(buildVarRegion(support, ["wght", "opsz", "YAKU"]))
    regions.RegionCount = len(regions.Region)
    rows = []
    moves = {}
    for char in PUNCTUATION:
        name = cmap[ord(char)]
        width, left = metrics[name]
        narrow, bearing = metrics[ss09[name]]
        minimum = em // 2
        # Follow ss09's asymmetric placement for opening/closing brackets.
        # Extrapolate its bearing slope in the opposite direction at full width.
        slope = (left - bearing) / (width - narrow)
        shifts = [round((target - width) * slope) for target in (minimum, em)]
        if char == "？":
            # Its ss09 alternate is wider than half an em. Center Regular
            # there: centering the Thin default overhangs at ExtraBold.
            glyphs = font.getGlyphSet(location={"wght": 400})
            pen = ControlBoundsPen(glyphs)
            glyphs[name].draw(pen)
            left, _, right, _ = pen.bounds
            shifts[0] = round((minimum - left - right) / 2)
        tuples = font["gvar"].variations[name]
        optical, = (v for v in tuples if v.axes == {"opsz": HIGH})
        # Display moves the outline itself. Cancel this translation at
        # YAKU endpoints through the left phantom.
        translation, = {p[0] for p in optical.coordinates[:-4] if p is not None}
        dw = optical.coordinates[-3][0]
        index = hvar.AdvWidthMap.mapping[name]
        data = store.VarData[index >> 16]
        if not optical_only(regions, data) or data.Item[index & 65535] != [dw]:
            raise ValueError(f"Unexpected advance model for {char}")
        row = [dw]
        low, high = spacing_deltas(width, minimum, em)
        moves[name] = [
            (-shifts[0], low), (-shifts[1], high),
            (translation, -dw), (translation, -dw),
        ]
        for support, (dx, dw) in zip(supports[1:], moves[name]):
            # Only the horizontal phantom points move. Leave the outline,
            # vertical metrics and ss09 alternate untouched.
            points = [None] * (len(optical.coordinates) - 4)
            points.extend([(dx, 0), (dx + dw, 0), None, None])
            tuples.append(TupleVariation(support, points))
            row.append(dw)
        hvar.AdvWidthMap.mapping[name] = (len(store.VarData) << 16) | len(rows)
        rows.append(row)
    store.VarData.append(buildVarData(list(range(start, regions.RegionCount)), rows))
    store.VarDataCount = len(store.VarData)
    vary_halt(font, supports[1:], moves)
    add_vertical_forms(font, moves)
    add_vertical_spacing(font, supports[1:3])


def add_vertical_forms(font, moves):
    """Keep vertical centering independent of the renderer's advance source."""
    vert = list(substitution_tables(font, {"vert"}))
    vrt2 = list(substitution_tables(font, {"vrt2"}))
    replaced = {base for mapping in vert + vrt2 for base in mapping}
    copies = {name: name + ".vert" for name in moves if name not in replaced}
    # Noto shares a SingleSubst between vert and vrt2. Update each feature
    # once even if they stop sharing it or only vert is present.
    for tables in (vert, vrt2):
        if tables:
            tables[0].update(copies)
    for mapping in substitution_tables(font, {"ss09"}):
        mapping.update({dst: mapping[src] for src, dst in copies.items() if src in mapping})

    hvar = font["HVAR"].table
    heights = font["VVAR"].table.AdvHeightMap.mapping
    store = hvar.VarStore
    zero = len(store.VarData) << 16
    store.VarData.append(buildVarData([0], [[0]]))
    store.VarDataCount = len(store.VarData)
    glyf = font["glyf"]
    metrics = font["hmtx"], font["vmtx"]
    variations = font["gvar"].variations
    font.setGlyphOrder(font.getGlyphOrder() + list(copies.values()))
    for src, dst in copies.items():
        glyf[dst] = deepcopy(glyf[src])
        for table in metrics:
            table[dst] = table[src]
        heights[dst] = heights[src]
        hvar.AdvWidthMap.mapping[dst] = zero
        variations[dst] = deepcopy(variations[src])
        for term in variations[dst]:
            # -L - (W + R - L)/2 == -(L + R)/2 - W/2. Micro's
            # symmetric tracking also averages to zero on these glyphs.
            left, right = [(p or (0, 0))[0] for p in term.coordinates[-4:-2]]
            term.coordinates[-4:-2] = [(round((left + right) / 2), 0)] * 2

    for tag in ("halt", "vhal"):
        lookup, values = position_values(font, tag)
        values.update({dst: values[src] for src, dst in copies.items() if src in values})
        lookup.SubTable = buildSinglePos(values, font.getReverseGlyphMap())
        lookup.SubTableCount = len(lookup.SubTable)


def add_vertical_spacing(font, supports):
    """Keep optical tracking in vmtx/VVAR. Only the body cut varies in GPOS."""
    lookup, values = position_values(font, "vhal")
    for mapping in substitution_tables(font, {"vert"}):
        values.update({dst: values[src] for src, dst in mapping.items() if src in values})
    ss09 = alternates(font)
    store = font["GDEF"].table.VarStore
    rows = []

    def adjustment(half, default, residual):
        fields = {}
        for (field, device), target, base in zip(
            (("YPlacement", "YPlaDevice"), ("YAdvance", "YAdvDevice")), half, default, strict=True
        ):
            row = list(spacing_deltas(base, target, 0))
            if residual:
                fields[field] = target - base
                row = [-d for d in row]
            if any(row):
                if row not in rows:
                    rows.append(row)
                fields[device] = buildVarDevTable((len(store.VarData) << 16) | rows.index(row))
        return buildValue(fields)

    normal, remaining = {}, {}
    metrics = font["vmtx"]
    for name, value in values.items():
        height, top = metrics[name]
        # vhal removes half the body even for marks with a full UPM cell.
        # The direct masters already include tracking in both advances.
        half = value.YPlacement, value.YAdvance
        if metrics[ss09[name]] != (height + half[1], top - half[0]):
            raise ValueError(f"Inconsistent vertical ss09 for {name}")
        default = _scale_position_adjustment(half, RUNTIME_PALT_BASE_SCALE)
        metrics[name] = height + default[1], top - default[0]
        # The default YAKU cut can invalidate component metrics after the merge.
        _clear_conflicting_metrics(font, name)
        normal[name] = adjustment(half, default, residual=False)
        remaining[name] = adjustment(half, default, residual=True)

    regions = store.VarRegionList
    start = len(regions.Region)
    tags = [axis.axisTag for axis in font["fvar"].axes]
    regions.Region.extend(buildVarRegion(s, tags) for s in supports)
    regions.RegionCount = len(regions.Region)
    store.VarData.append(buildVarData(list(range(start, regions.RegionCount)), rows))
    store.VarDataCount = len(store.VarData)
    glyphs = font.getReverseGlyphMap()
    lookup.SubTable = buildSinglePos(remaining, glyphs)
    lookup.SubTableCount = len(lookup.SubTable)
    gpos = font["GPOS"].table
    vert, = (r.Feature for r in gpos.FeatureList.FeatureRecord if r.FeatureTag == "vert")
    vert.LookupListIndex.append(len(gpos.LookupList.Lookup))
    vert.LookupCount = len(vert.LookupListIndex)
    gpos.LookupList.Lookup.append(buildLookup(buildSinglePos(normal, glyphs)))
    gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)


def build():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with TTFont(SOURCE) as font:
        add_spacing(font)
        font.save(OUTPUT)
    encode(OUTPUT)


if __name__ == "__main__":
    build()
