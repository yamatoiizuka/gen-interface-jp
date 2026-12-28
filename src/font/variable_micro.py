"""Extend opsz below Normal with Japanese horizontal tracking only."""

from copy import deepcopy
import unicodedata

from fontTools.ttLib import TTFont
from fontTools.unicodedata import script

from .build import _is_cjk_codepoint, _is_kana_or_punct_codepoint
from .variable import MICRO_VF as OUTPUT, YAKU_VF as SOURCE, save_and_encode
from .variable_yaku import HIGH, LOW, PUNCTUATION, PUNCTUATION_AXIS, alternates, vary_halt
from .variation_tables import (append_var_data, feature_subtables, horizontal_phantoms,
                               optical_only, region_indices)

MICRO = 8
KANA_MARKS = {0x3099, 0x309A}
# Rounded Display advance deltas identify the base and kana tracking classes.
# Micro adds 27 or 40 units to the Normal advance, respectively.
BASE_DISPLAY_DELTAS = (-56, -57)
KANA_DISPLAY_DELTAS = (-85, -86)
BASE_TRACKING = 27
KANA_TRACKING = 40
# Cancel the extra tracking at both PNWD endpoints to keep their widths exact.
PUNCTUATION_TRACKING = [40, -40, -40]


def ccmp_sequences(font):
    """Map directly encodable ccmp ligature inputs to their output glyph."""
    reverse = {name: cp for cp, name in font.getBestCmap().items()}
    result = {}
    for table in feature_subtables(font, "GSUB", {"ccmp"}, unique=True):
        for base, ligatures in getattr(table, "ligatures", {}).items():
            for lig in ligatures:
                inputs = [base, *lig.Component]
                if all(n in reverse for n in inputs):
                    result[tuple(reverse[n] for n in inputs)] = lig.LigGlyph
    return result


def kana_pairs(font):
    """Map single-glyph kana inputs to their encoded composition, if any."""
    pairs = {seq: None for seq in ccmp_sequences(font)
             if len(seq) == 2 and seq[1] in KANA_MARKS}
    for cp in font.getBestCmap():
        seq = tuple(map(ord, unicodedata.normalize("NFD", chr(cp))))
        if len(seq) == 2 and seq[1] in KANA_MARKS:
            pairs[seq] = cp
    return pairs


def japanese_glyphs(font):
    """Include Japanese variant forms without widening Latin or shared symbols."""
    names = set()
    cmap = font.getBestCmap()
    for cp, name in cmap.items():
        if (_is_cjk_codepoint(cp) or _is_kana_or_punct_codepoint(cp)
                or cp in (0x3000, 0xFF0F, 0xFF3C)
                or script(chr(cp)) in {"Hani", "Hira", "Kana"}):
            names.add(name)
    for table in font["cmap"].tables:
        for pairs in getattr(table, "uvsDict", {}).values():
            names.update(n for cp, n in pairs if n and cmap.get(cp) in names)
    ligatures = ccmp_sequences(font)
    names.update(cmap[cp] if cp is not None else ligatures[seq]
                 for seq, cp in kana_pairs(font).items())
    for table in feature_subtables(font, "GSUB", {"jp78", "jp83", "jp90", "locl", "nlck"}):
        mapping = getattr(table, "mapping", {})
        names.update(target for base, target in mapping.items() if base in names)
    # A UVS can select a vertical form even in horizontal text.
    names.update(target for base, target in alternates(font).items() if base in names)
    return names


def _add_micro_label(font):
    stat = font["STAT"].table
    label = deepcopy(next(v for v in stat.AxisValueArray.AxisValue
                          if v.Format == 1 and v.AxisIndex == 1 and v.Value == 14))
    label.Value, label.Flags = MICRO, 0
    label.ValueNameID = font["name"].addName("Micro", platforms=[(3, 1, 0x409)])
    stat.AxisValueArray.AxisValue.append(label)
    stat.AxisValueCount += 1


def _add_tracking(font):
    # Normal is still zero in normalized coordinates. All existing opsz
    # regions (including Inter kerning) stay on the positive side.
    hvar = font["HVAR"].table
    store = hvar.VarStore
    regions = store.VarRegionList
    supports = [{"opsz": LOW}, {"opsz": LOW, PUNCTUATION_AXIS: LOW},
                {"opsz": LOW, PUNCTUATION_AXIS: HIGH}]
    support_indices = region_indices(font, store, supports)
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
            changes = PUNCTUATION_TRACKING
        elif optical_only(regions, data) and row[0] in BASE_DISPLAY_DELTAS:
            changes = [BASE_TRACKING]
        elif optical_only(regions, data) and row[0] in KANA_DISPLAY_DELTAS:
            changes = [KANA_TRACKING]
        else:
            raise ValueError(f"Unexpected optical spacing for {name}: {row}")
        if old not in indices:
            refs = data.VarRegionIndex + support_indices[:len(changes)]
            indices[old] = append_var_data(store, refs, [row + changes]) << 16
        hvar.AdvWidthMap.mapping[name] = indices[old]
        tuples = font["gvar"].variations[name]
        coordinates = tuples[0].coordinates
        for support, delta in zip(supports, changes):
            half = delta // 2
            tuples.append(horizontal_phantoms(support, coordinates, -half, delta - half))
            if PUNCTUATION_AXIS in support:
                moves.setdefault(name, []).append((-half, delta))
    vary_halt(font, supports[1:], moves)


def add_micro(font):
    axes = font["fvar"].axes
    tags = [a.axisTag for a in axes]
    if tags != ["wght", "opsz", PUNCTUATION_AXIS] or axes[1].defaultValue != 14:
        raise ValueError(f"Expected the Gen {PUNCTUATION_AXIS} profile with opsz default 14")
    axes[1].minValue = MICRO
    _add_micro_label(font)
    _add_tracking(font)


def build():
    with TTFont(SOURCE) as font:
        add_micro(font)
        save_and_encode(font, OUTPUT)


if __name__ == "__main__":
    build()
