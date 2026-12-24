"""Extend opsz below Normal with Japanese horizontal tracking only."""

from copy import deepcopy

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.unicodedata import script
from fontTools.varLib.builder import buildVarData, buildVarRegion

from .build import _is_cjk_codepoint, _is_kana_or_punct_codepoint
from .variable_delivery import encode
from .variable_yaku import HIGH, LOW, OUTPUT as SOURCE, PUNCTUATION, optical_only, vary_halt

OUTPUT = SOURCE.parent.parent / "micro" / SOURCE.name
MICRO = 8


def japanese_glyphs(font):
    """Include Japanese variant forms without widening Latin or shared symbols."""
    names = set()
    for cp, name in font.getBestCmap().items():
        if (_is_cjk_codepoint(cp) or _is_kana_or_punct_codepoint(cp)
                or cp in (0x3000, 0xFF0F, 0xFF3C)
                or script(chr(cp)) in {"Hani", "Hira", "Kana"}):
            names.add(name)
    for table in font["cmap"].tables:
        for pairs in getattr(table, "uvsDict", {}).values():
            names.update(n for cp, n in pairs if n and _is_cjk_codepoint(cp))
    gsub = font["GSUB"].table
    for record in gsub.FeatureList.FeatureRecord:
        if record.FeatureTag not in {"jp78", "jp83", "jp90", "locl", "nlck"}:
            continue
        for index in record.Feature.LookupListIndex:
            for table in gsub.LookupList.Lookup[index].SubTable:
                mapping = getattr(getattr(table, "ExtSubTable", table), "mapping", {})
                names.update(target for base, target in mapping.items() if base in names)
    return names


def add_micro(font):
    axes = font["fvar"].axes
    tags = [a.axisTag for a in axes]
    if tags != ["wght", "opsz", "YAKU"] or axes[1].defaultValue != 14:
        raise ValueError("Expected the Gen YAKU profile with opsz default 14")
    axes[1].minValue = MICRO
    stat = font["STAT"].table
    label = deepcopy(next(v for v in stat.AxisValueArray.AxisValue
                          if v.Format == 1 and v.AxisIndex == 1 and v.Value == 14))
    label.Value, label.Flags = MICRO, 0
    label.ValueNameID = font["name"].addName("Micro")
    stat.AxisValueArray.AxisValue.append(label)
    stat.AxisValueCount += 1

    # Normal is still zero in normalized coordinates. All existing opsz
    # regions (including Inter kerning) stay on the positive side.
    hvar = font["HVAR"].table
    store = hvar.VarStore
    regions = store.VarRegionList
    start = len(regions.Region)
    supports = [{"opsz": LOW}, {"opsz": LOW, "YAKU": LOW},
                {"opsz": LOW, "YAKU": HIGH}]
    for support in supports:
        regions.Region.append(buildVarRegion(support, tags))
    regions.RegionCount = len(regions.Region)
    cmap = font.getBestCmap()
    punctuation = {cmap[ord(c)] for c in PUNCTUATION}
    indices = {}
    moves = {}
    for name in sorted(japanese_glyphs(font)):
        old = hvar.AdvWidthMap.mapping[name]
        data = store.VarData[old >> 16]
        row = data.Item[old & 65535]
        if not any(row):  # Zero-width marks and untracked glyphs.
            continue
        # Preserve the existing two tracking classes, including the
        # ideographic space and variants. Split the extra width evenly.
        if name in punctuation:
            changes = [40, -40, -40]  # Keep both YAKU endpoints exact.
        elif optical_only(regions, data) and row[0] in (-56, -57):
            changes = [27]
        elif optical_only(regions, data) and row[0] in (-85, -86):
            changes = [40]
        else:
            raise ValueError(f"Unexpected optical spacing for {name}: {row}")
        if old not in indices:
            refs = data.VarRegionIndex + list(range(start, start + len(changes)))
            indices[old] = len(store.VarData) << 16
            store.VarData.append(buildVarData(refs, [row + changes]))
        hvar.AdvWidthMap.mapping[name] = indices[old]
        tuples = font["gvar"].variations[name]
        count = len(tuples[0].coordinates) - 4
        for support, delta in zip(supports, changes):
            half = delta // 2
            points = [None] * count + [(-half, 0), (delta - half, 0), None, None]
            tuples.append(TupleVariation(support, points))
            if "YAKU" in support:
                moves.setdefault(name, []).append((-half, delta))
    store.VarDataCount = len(store.VarData)
    vary_halt(font, supports[1:], moves)


def build():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with TTFont(SOURCE) as font:
        add_micro(font)
        font.save(OUTPUT)
    encode(OUTPUT)


if __name__ == "__main__":
    build()
