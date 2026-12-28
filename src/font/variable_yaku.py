"""Add an optional punctuation spacing axis to the Inter VF."""

from copy import deepcopy

from fontTools.pens.boundsPen import ControlBoundsPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._f_v_a_r import Axis
from fontTools.otlLib.builder import buildLookup, buildSinglePos, buildValue
from fontTools.varLib.builder import buildVarData, buildVarDevTable, buildVarRegionAxis

from .build import PALT_FEATURE_CHARS, RUNTIME_PALT_BASE_SCALE
from .noto_master import STORES
from .proportional import (_clear_conflicting_metrics, _install_contextual_spacing,
                           _scale_position_adjustment, substitution_tables)
from .variable import VF as SOURCE, YAKU_VF as OUTPUT, save_and_encode
from .variation_tables import (append_var_data, horizontal_phantoms, optical_only,
                               position_values, region_indices, replace_single_pos)

PUNCTUATION_AXIS = "PNWD"
DEFAULT = round(100 - 50 * RUNTIME_PALT_BASE_SCALE)
# Fullwidth symbols outside the half-em punctuation group keep Gen spacing.
PUNCTUATION = tuple(c for c in PALT_FEATURE_CHARS if c not in "〒＃＄＆＊￥")
LOW = (-1, -1, 0)
HIGH = (0, 1, 1)
HALT_FIELDS = (("XPlacement", "XPlaDevice", 1), ("XAdvance", "XAdvDevice", -1))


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
    axis.axisTag = PUNCTUATION_AXIS
    axis.axisNameID = font["name"].addName("Punctuation Width", platforms=[(3, 1, 0x409)])
    font["name"].setName("約物幅", axis.axisNameID, 3, 1, 0x411)
    axis.minValue, axis.defaultValue, axis.maxValue = 50, DEFAULT, 100
    fvar = font["fvar"]
    fvar.axes.append(axis)
    for instance in fvar.instances:
        instance.coordinates[PUNCTUATION_AXIS] = DEFAULT
    font["avar"].segments[PUNCTUATION_AXIS] = {-1: -1, 0: 0, 1: 1}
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


def _add_halt_devices(store, added, values, moves):
    # First pass. Give every glyph its own record and device pair.
    outer = len(store.VarData)
    rows = []
    for name, pairs in moves.items():
        old = values[name]
        record = {}
        for i, (field, device, sign) in enumerate(HALT_FIELDS):
            record[field] = getattr(old, field, 0)
            record[device] = buildVarDevTable((outer << 16) | len(rows))
            rows.append([sign * pair[i] for pair in pairs])
        values[name] = buildValue(record)
    append_var_data(store, added, rows, optimize=False)


def _extend_halt_devices(store, added, values, moves):
    # Later passes extend the rows of the existing devices in place.
    outer, = {getattr(values[name], device).StartSize
              for name in moves for _, device, _ in HALT_FIELDS}
    data = store.VarData[outer]
    rows = [row + [0] * len(added) for row in data.Item]
    for name, pairs in moves.items():
        for i, (_, device, sign) in enumerate(HALT_FIELDS):
            row = rows[getattr(values[name], device).EndSize]
            row[-len(added):] = [sign * pair[i] for pair in pairs]
    store.VarData[outer] = buildVarData(data.VarRegionIndex + added, rows, optimize=False)


def vary_halt(font, supports, moves):
    """Cancel phantom moves under halt, so it yields the same half-width form.

    moves maps a glyph to one (left phantom dx, advance dw) pair per support.
    """
    lookup, values = position_values(font, "halt")
    store = font["GDEF"].table.VarStore
    added = region_indices(font, store, supports)
    if any(hasattr(values[name], device) for name in moves for _, device, _ in HALT_FIELDS):
        _extend_halt_devices(store, added, values, moves)
        return
    _add_halt_devices(store, added, values, moves)
    if lookup.LookupType != 1:
        raise ValueError("Expected a plain single adjustment lookup for halt")
    replace_single_pos(lookup, values, font.getReverseGlyphMap())


def spacing_deltas(default, half, full):
    """PNWD endpoint deltas from the baked default. Common tracking cancels."""
    return half - default, full - default


def _punctuation_moves(font, char, name, alternate):
    """Return the left phantom and advance deltas for half and full width."""
    metrics = font["hmtx"].metrics
    width, left = metrics[name]
    narrow, bearing = metrics[alternate]
    em = font["head"].unitsPerEm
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
    low, high = spacing_deltas(width, minimum, em)
    return (-shifts[0], low), (-shifts[1], high)


def add_spacing(font):
    add_axis(font)
    cmap = font.getBestCmap()
    ss09 = alternates(font)
    hvar = font["HVAR"].table
    store = hvar.VarStore
    regions = store.VarRegionList
    # Keep the current opsz spacing at the default. Cancel it progressively
    # towards both endpoints so half and full remain fixed across opsz.
    supports = [{"opsz": HIGH}, {PUNCTUATION_AXIS: LOW}, {PUNCTUATION_AXIS: HIGH},
                {"opsz": HIGH, PUNCTUATION_AXIS: LOW}, {"opsz": HIGH, PUNCTUATION_AXIS: HIGH}]
    indices = region_indices(font, store, supports)
    rows = []
    moves = {}
    for char in PUNCTUATION:
        name = cmap[ord(char)]
        half, full = _punctuation_moves(font, char, name, ss09[name])
        tuples = font["gvar"].variations[name]
        optical, = (v for v in tuples if v.axes == {"opsz": HIGH})
        # Display moves the outline itself. Cancel this translation at
        # PNWD endpoints through the left phantom.
        translation, = {p[0] for p in optical.coordinates[:-4] if p is not None}
        dw = optical.coordinates[-3][0]
        index = hvar.AdvWidthMap.mapping[name]
        data = store.VarData[index >> 16]
        if not optical_only(regions, data) or data.Item[index & 65535] != [dw]:
            raise ValueError(f"Unexpected advance model for {char}")
        row = [dw]
        moves[name] = [half, full, (translation, -dw), (translation, -dw)]
        for support, (dx, dw) in zip(supports[1:], moves[name]):
            # Only the horizontal phantom points move. Leave the outline,
            # vertical metrics and ss09 alternate untouched.
            tuples.append(horizontal_phantoms(support, optical.coordinates, dx, dx + dw))
            row.append(dw)
        hvar.AdvWidthMap.mapping[name] = (len(store.VarData) << 16) | len(rows)
        rows.append(row)
    append_var_data(store, indices, rows)
    vary_halt(font, supports[1:], moves)
    add_vertical_forms(font, moves)
    add_vertical_spacing(font, supports[1:3])
    # Match the final GSUB forms and reuse the variable half-width lookups.
    _install_contextual_spacing(font)
    _install_contextual_spacing(font, vertical=True)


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
    zero = append_var_data(store, [0], [[0]]) << 16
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
        replace_single_pos(lookup, values, font.getReverseGlyphMap())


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
        # The default PNWD cut can invalidate component metrics after the merge.
        _clear_conflicting_metrics(font, name)
        normal[name] = adjustment(half, default, residual=False)
        remaining[name] = adjustment(half, default, residual=True)

    indices = region_indices(font, store, supports)
    append_var_data(store, indices, rows)
    glyphs = font.getReverseGlyphMap()
    replace_single_pos(lookup, remaining, glyphs)
    gpos = font["GPOS"].table
    vert, = (r.Feature for r in gpos.FeatureList.FeatureRecord if r.FeatureTag == "vert")
    vert.LookupListIndex.append(len(gpos.LookupList.Lookup))
    vert.LookupCount = len(vert.LookupListIndex)
    gpos.LookupList.Lookup.append(buildLookup(buildSinglePos(normal, glyphs)))
    gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)


def build():
    with TTFont(SOURCE) as font:
        add_spacing(font)
        save_and_encode(font, OUTPUT)


if __name__ == "__main__":
    build()
