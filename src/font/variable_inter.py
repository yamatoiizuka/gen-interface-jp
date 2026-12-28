"""Combine the adjusted Japanese master with the direct Inter grid."""

from fontTools.ttLib import TTFont

from .variable import DIRECT_VF as SOURCE, MASTER, VF as OUTPUT, save_and_encode


def replace_japanese(font):
    japanese = TTFont(MASTER)
    for name in japanese.getGlyphOrder():
        font["glyf"][name] = japanese["glyf"][name]
        for tag in ("hmtx", "vmtx"):
            font[tag][name] = japanese[tag][name]
        font["gvar"].variations[name] = japanese["gvar"].variations[name]


def build():
    font = TTFont(SOURCE)
    replace_japanese(font)

    for record in font["name"].names:
        if record.nameID == 10:
            record.string = record.toUnicode().replace("Inter Thin", "Inter")
    save_and_encode(font, OUTPUT)


if __name__ == "__main__":
    build()
