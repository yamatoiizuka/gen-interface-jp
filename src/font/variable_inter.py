"""Combine the adjusted Japanese master with the direct Inter grid."""
import argparse

from fontTools.ttLib import TTFont
from fontTools.varLib import HVAR_FIELDS, _add_VHVAR, _merge_OTL

from .build import WEIGHTS
from .noto_master import MASTER, STORES, calibrate, weight_map
from .variable import VF, grid_model
from .variable_delivery import encode
from .variable_direct import DIRECT, direct_grid

OUTPUT = DIRECT.parent / "v2" / VF.name
SEVEN = OUTPUT.parent / "seven" / VF.name
WEIGHT_SETS = {
    7: (100, 200, 300, 400, 500, 600, 800),
    8: tuple(w for w, _, _ in WEIGHTS),
}
TAGS = ["wght", "opsz"]


def replace_japanese(font):
    japanese = TTFont(MASTER)
    for name in japanese.getGlyphOrder():
        font["glyf"][name] = japanese["glyf"][name]
        for tag in ("hmtx", "vmtx"):
            font[tag][name] = japanese[tag][name]
        font["gvar"].variations[name] = japanese["gvar"].variations[name]
    return set(font.getGlyphOrder()) - set(japanese.getGlyphOrder())


def inter_weight(w):
    return w + 0.25 * max(0, 200 - w) - 0.25 * max(0, w - 700)


def build(count=8):
    font = TTFont(DIRECT / VF.name)
    calibrate(font)
    latin = replace_japanese(font)
    mapping = weight_map()
    weights = WEIGHT_SETS[count]
    peaks = [x for x, (w, _, _) in zip(mapping, WEIGHTS, strict=True) if w in weights]
    model = grid_model(TAGS, [mapping[x] for x in peaks])
    # Direct gvar uses neighbour supports: at a knot only its own delta
    # contributes, so removing a knot only changes the adjacent supports.
    spans = {s["wght"][1]: s["wght"] for s in model.supports if "wght" in s}
    for name in latin:
        terms = font["gvar"].variations[name]
        kept = []
        for v in terms:
            if "wght" in v.axes:
                peak = mapping[v.axes["wght"][1]]
                if peak not in spans:
                    continue
                v.axes["wght"] = spans[peak]
            kept.append(v)
        font["gvar"].variations[name] = kept

    grid = [(w, TTFont(path)) for _, w, _, path in direct_grid()]
    masters = [m for w, m in grid if w in weights]
    all_masters = [m for _, m in grid]
    # Keep all eight Japanese advance samples, including weight-dependent
    # Noto widths. Only the Inter widths follow the reduced grid.
    full = grid_model(TAGS, list(mapping.values()))

    def advances():
        data = {}
        for name in font.getGlyphOrder():
            samples = masters if name in latin else all_masters
            widths = [m["hmtx"][name][0] for m in samples]
            data[name] = (model if name in latin else full).getDeltasAndSupports(widths, round=round)
        return data, {}

    del font["HVAR"]
    _add_VHVAR(font, TAGS, HVAR_FIELDS, advances)
    # Rebuild positioning and its shared variation store as a pair.
    regular = TTFont(next(path for f, w, _, path in direct_grid()
                          if w == 400 and f["interOpsz"] == 14))
    for tag in ("GPOS", "GDEF"):
        font[tag] = regular[tag]
    gsub = font["GSUB"]
    del font["GSUB"]
    for master in masters:
        del master["GSUB"]
    _merge_OTL(font, model, masters, TAGS)
    font["GSUB"] = gsub
    for record in font["name"].names:
        if record.nameID == 10:
            record.string = record.toUnicode().replace("Noto Sans JP Thin", "Noto Sans JP").replace(
                "Inter Regular", "Inter")
    path = OUTPUT if count == 8 else SEVEN
    path.parent.mkdir(parents=True, exist_ok=True)
    font.save(path)
    print(path, flush=True)
    encode(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--masters", type=int, choices=WEIGHT_SETS, default=8)
    build(parser.parse_args().masters)
