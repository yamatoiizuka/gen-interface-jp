"""Shared OpenType lookup and variation table operations."""
from fontTools.otlLib.builder import buildSinglePos
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.builder import buildVarData, buildVarRegion


def feature_lookups(font, table, tags, *, unique=False):
    """Visit lookups in feature order, or once per index in LookupList order."""
    layout = font[table].table
    indices = (i for r in layout.FeatureList.FeatureRecord if r.FeatureTag in tags
               for i in r.Feature.LookupListIndex)
    if unique:
        indices = sorted(set(indices))
    for index in indices:
        yield layout.LookupList.Lookup[index]


def subtables(lookup):
    for table in lookup.SubTable:
        yield getattr(table, "ExtSubTable", table)


def feature_subtables(font, table, tags, *, unique=False):
    for lookup in feature_lookups(font, table, tags, unique=unique):
        yield from subtables(lookup)


def position_values(font, tag):
    lookup, = feature_lookups(font, "GPOS", {tag}, unique=True)
    values = {}
    for table in subtables(lookup):
        for i, name in enumerate(table.Coverage.glyphs):
            values[name] = table.Value if table.Format == 1 else table.Value[i]
    return lookup, values


def replace_single_pos(lookup, values, glyphs):
    lookup.SubTable = buildSinglePos(values, glyphs)
    lookup.SubTableCount = len(lookup.SubTable)


def region_indices(font, store, supports):
    """Return store-local indices in delta order, sharing identical axis supports."""
    tags = [axis.axisTag for axis in font["fvar"].axes]
    regions = store.VarRegionList
    indices = []
    for support in supports:
        region = buildVarRegion(support, tags)
        try:
            index = regions.Region.index(region)
        except ValueError:
            index = len(regions.Region)
            regions.Region.append(region)
        indices.append(index)
    regions.RegionCount = len(regions.Region)
    return indices


def append_var_data(store, indices, rows, *, optimize=True):
    outer = len(store.VarData)
    store.VarData.append(buildVarData(indices, rows, optimize=optimize))
    store.VarDataCount = len(store.VarData)
    return outer


def optical_only(regions, data):
    """HVAR region indices depend on the order in which stores are built."""
    return len(data.VarRegionIndex) == 1 and [
        a.PeakCoord for a in regions.Region[data.VarRegionIndex[0]].VarRegionAxis
    ] == [0, 1, 0]


def horizontal_phantoms(support, coordinates, left, right):
    """Leave the left phantom unspecified for advance-only deltas."""
    points = [None] * len(coordinates)
    if left is not None:
        points[-4] = (left, 0)
    points[-3] = (right, 0)
    return TupleVariation(support, points)
