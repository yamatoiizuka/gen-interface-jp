"""Audit variation data and compare all Micro advances with the saved baseline."""
from collections import Counter
from itertools import product

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib.iup import iup_delta

from font.build import PALT_FEATURE_CHARS
from font.noto_master import MASTER
from font.variable_inter import OUTPUT
from font.variable_micro import OUTPUT as MICRO, kana_pairs
from font.variable_yaku import PUNCTUATION_AXIS, OUTPUT as PUNCTUATION_VF, alternates


def inventory(path):
    font = TTFont(path)
    jp = set(TTFont(MASTER).getGlyphOrder())
    jp.update(n for n in font.getGlyphOrder() if n.endswith(".vert") and n[:-5] in jp)
    tuples, points, phantom = Counter(), Counter(), Counter()
    crosses = set()
    for name, terms in font["gvar"].variations.items():
        for term in terms:
            key = ("JP" if name in jp else "Inter", "+".join(sorted(term.axes)))
            tuples[key] += 1
            points[key] += sum(p is not None for p in term.coordinates[:-4])
            phantom[key] += sum(p is not None for p in term.coordinates[-4:])
            if name in jp and ("opsz" in term.axes or PUNCTUATION_AXIS in term.axes):
                if "wght" in term.axes:
                    crosses.add(name)
                g = font["glyf"][name]
                if not g.numberOfContours:
                    continue
                coords = list(g.coordinates) + [(0, 0)] * 4
                delta = iup_delta(term.coordinates, coords, g.endPtsOfContours)
                (dx, dy), = set(delta[:-4])
                if dx:
                    assert sum(p is not None for p in term.coordinates[:-4]) == g.numberOfContours
                assert dy == 0 and ("wght" not in term.axes or dx == 0)
    print(path, font.reader.tables["gvar"].length, "JP crosses", len(crosses))
    for key in sorted(tuples):
        print(*key, tuples[key], points[key], phantom[key])


def halt(font):
    buf = hb.Buffer()
    buf.add_str("。")
    buf.guess_segment_properties()
    hb.shape(font, buf, {"halt": True})
    return buf.glyph_positions[0].x_advance


def compare():
    old = OUTPUT.parents[3] / "dist-baseline/variable/delivery/inter-2048/micro" / OUTPUT.name
    a, b = [hb.Font(hb.Face(p.read_bytes())) for p in (old, MICRO)]
    with TTFont(MICRO) as built:
        copies = built.getGlyphOrder()[a.face.glyph_count:]
        assert len(copies) == 8 and all(n.endswith(".vert") for n in copies)

    def cmap_ids(path):
        font = TTFont(path)
        return {cp: font.getGlyphID(n) for cp, n in font.getBestCmap().items()}
    assert cmap_ids(old) == cmap_ids(MICRO)
    current = TTFont(MICRO)
    jp = {current.getGlyphID(n) for n in TTFont(MASTER).getGlyphOrder()}
    # Compare against the archived build including only the intentional
    # additions to the two existing tracking classes.
    cmap = current.getBestCmap()
    ss09 = alternates(current)
    added = {current.getGlyphID(ss09[cmap[ord(ch)]]): 40 for ch in PALT_FEATURE_CHARS}
    for table in current["cmap"].tables:
        for pairs in getattr(table, "uvsDict", {}).values():
            for cp, name in pairs:
                if name and chr(cp) in PALT_FEATURE_CHARS:
                    added[current.getGlyphID(name)] = 27
                    if name in ss09:
                        added[current.getGlyphID(ss09[name])] = 27
    with TTFont(old) as archived:
        kana = kana_pairs(archived)
    assert len(kana) == 82
    for seq, cp in kana.items():
        buf = hb.Buffer()
        buf.add_codepoints(list(seq))
        buf.guess_segment_properties()
        hb.shape(b, buf)
        info, = buf.glyph_infos
        if cp is None:
            added[info.codepoint] = 27
        else:
            assert info.codepoint == b.get_nominal_glyph(cp)
    assert Counter(added.values()) == {27: 36, 40: 48}
    tracking = {}
    mismatches = 0
    for o, w in product((8, 14, 32), range(100, 801, 100)):
        values = []
        for y in (50, 83, 100):
            for font in (a, b):
                font.set_variations({"opsz": o, "wght": w, PUNCTUATION_AXIS: y})
            diffs = [b.get_glyph_h_advance(i) - a.get_glyph_h_advance(i)
                     for i in range(a.face.glyph_count)]
            if o == 8:
                for gid, increase in added.items():
                    diffs[gid] -= increase
            errors = Counter(("JP" if i in jp else "Inter", d)
                             for i, d in enumerate(diffs) if d)
            if o == 8:
                tracking[w, y] = diffs
            if o == 14:
                assert tracking[w, y] == diffs
            mismatches += sum(count for (script, _), count in errors.items() if script == "JP")
            if errors:
                print("advance mismatch", o, w, y, errors)
            values.append(halt(b))
        print(o, w, values)
        assert len(set(values)) == 1
    if mismatches:
        raise SystemExit(f"{mismatches} Japanese advance mismatches")


if __name__ == "__main__":
    for path in (MASTER, OUTPUT, PUNCTUATION_VF, MICRO):
        inventory(path)
    compare()
