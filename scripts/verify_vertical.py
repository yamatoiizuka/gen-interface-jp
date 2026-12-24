"""Check Japanese origins against the regenerated static faces, including vertical layout."""
from collections import Counter

import uharfbuzz as hb
from fontTools.ttLib import TTFont

from font.noto_master import MASTER
from font.variable import GRID, VF, location
from font.variable_micro import OUTPUT as MICRO
from font.variable_yaku import OUTPUT as YAKU


def shaped(font, chars, feature):
    buf = hb.Buffer()
    buf.add_codepoints(chars)
    buf.direction, buf.script, buf.language = "ttb", "hani", "ja"
    hb.shape(font, buf, {"vert": True, feature: True})
    return [(g.codepoint, p.y_offset) for g, p in zip(buf.glyph_infos, buf.glyph_positions)]


def verify(source):
    with TTFont(MASTER) as master, TTFont(source) as vf:
        names = set(master.getGlyphOrder())
        ids = [vf.getGlyphID(n) for n in names]
        chars = sorted(cp for cp, name in vf.getBestCmap().items() if name in names)
    variable = hb.Font(hb.Face(source.read_bytes()))
    print(source.parent.name, "glyphs", len(ids), "codepoints", len(chars))
    errors = Counter()
    for family, w, _, path in GRID:
        variable.set_variations(location(family, w))
        static = hb.Font(hb.Face(path.read_bytes()))
        errors["origin"] += sum(variable.get_glyph_v_origin(i)[1] != static.get_glyph_v_origin(i)[1]
                                for i in ids)
        errors["advance"] += sum(variable.get_glyph_v_advance(i) != static.get_glyph_v_advance(i)
                                 for i in ids)
        for feature in ("vert", "vhal", "ss09"):
            a = shaped(variable, chars, feature)
            b = shaped(static, chars, feature)
            if [i for i, _ in a] != [i for i, _ in b]:
                raise SystemExit(f"Glyph mismatch: {source} {path} {feature}")
            errors[feature] += sum(x != y for x, y in zip(a, b, strict=True))
    print(len(GRID), "locations", errors)
    return sum(errors.values())


if __name__ == "__main__":
    if sum(verify(source) for source in (VF, YAKU, MICRO)):
        raise SystemExit(1)
