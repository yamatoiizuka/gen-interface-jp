"""Combine the adjusted Japanese master with the direct Inter grid."""

from fontTools.ttLib import TTFont

from .noto_master import MASTER, calibrate, weight_map
from .variable import VF, encode
from .variable_direct import DIRECT

OUTPUT = VF


def replace_japanese(font):
    japanese = TTFont(MASTER)
    for name in japanese.getGlyphOrder():
        font["glyf"][name] = japanese["glyf"][name]
        for tag in ("hmtx", "vmtx"):
            font[tag][name] = japanese[tag][name]
        font["gvar"].variations[name] = japanese["gvar"].variations[name]
    return set(font.getGlyphOrder()) - set(japanese.getGlyphOrder())


def build():
    font = TTFont(DIRECT / VF.name)
    # Direct already contains all eight Inter knots in gvar, HVAR and
    # GPOS/GDEF. Move their supports together onto the Japanese curve.
    calibrate(font)
    latin = replace_japanese(font)
    mapping = weight_map()
    for name in latin:
        for term in font["gvar"].variations[name]:
            if "wght" in term.axes:
                term.axes["wght"] = tuple(mapping[x] for x in term.axes["wght"])

    for record in font["name"].names:
        if record.nameID == 10:
            record.string = record.toUnicode().replace("Noto Sans JP Thin", "Noto Sans JP").replace(
                "Inter Regular", "Inter")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    font.save(OUTPUT)
    encode(OUTPUT)


if __name__ == "__main__":
    build()
