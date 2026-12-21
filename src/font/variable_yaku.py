"""Add an optional horizontal punctuation spacing axis to the Inter VF."""

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._f_v_a_r import Axis
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.builder import buildVarData, buildVarRegion, buildVarRegionAxis

from .build import PALT_FEATURE_CHARS, RUNTIME_PALT_BASE_SCALE
from .variable_delivery import encode
from .variable_inter import OUTPUT as SOURCE, STORES

OUTPUT = SOURCE.parent / "yaku" / SOURCE.name
DEFAULT = round(100 - 50 * RUNTIME_PALT_BASE_SCALE)
# Fullwidth symbols outside the half-em punctuation group keep Gen spacing.
PUNCTUATION = tuple(c for c in PALT_FEATURE_CHARS if c not in "〒＃＄＆＊￥")
LOW = (-1, -1, 0)
HIGH = (0, 1, 1)


def alternates(font):
    gsub = font["GSUB"].table
    result = {}
    for record in gsub.FeatureList.FeatureRecord:
        if record.FeatureTag == "ss09":
            for index in record.Feature.LookupListIndex:
                for table in gsub.LookupList.Lookup[index].SubTable:
                    result.update(getattr(table, "ExtSubTable", table).mapping)
    return result


def add_axis(font):
    # Resolve lazy tuples and stores while the file still has two axes.
    for tag in (*STORES, "avar", "STAT"):
        font[tag]
    for name in font.getGlyphOrder():
        font["gvar"].variations[name]
    axis = Axis()
    axis.axisTag = "YAKU"
    axis.axisNameID = font["name"].addName("Punctuation Width")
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
            # Its ss09 alternate is wider than half an em. Center the
            # narrower endpoint to avoid overhang at Bold and ExtraBold.
            glyph = font["glyf"][name]
            shifts[0] = round((minimum - glyph.xMin - glyph.xMax) / 2)
        tuples = font["gvar"].variations[name]
        optical, = (v for v in tuples if v.axes == {"opsz": HIGH})
        a, b = (p[0] for p in optical.coordinates[-4:-2])
        index = hvar.AdvWidthMap.mapping[name]
        data = store.VarData[index >> 16]
        if data.VarRegionIndex != [0] or data.Item[index & 65535] != [b - a]:
            raise ValueError(f"Unexpected advance model for {char}")
        row = [b - a]
        for support, (dx, dw) in zip(supports[1:], [
            (-shifts[0], minimum - width), (-shifts[1], em - width),
            (-a, a - b), (-a, a - b),
        ]):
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


def build():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with TTFont(SOURCE) as font:
        add_spacing(font)
        font.save(OUTPUT)
    encode(OUTPUT)


if __name__ == "__main__":
    build()
