"""Measure the Micro CSS and validate the last matching slice for each character."""
from collections import Counter
import gzip
import unicodedata
from io import BytesIO
from itertools import product

import uharfbuzz as hb
from fontTools.ttLib import TTFont

from font.variable_micro import ccmp_sequences, kana_pairs
from font.variable_yaku import PUNCTUATION_AXIS
from webfont.variable import DEST, OUTPUT, plan, spacing_codepoints


KNOWN_DIFFERENCES = {
    tuple(map(ord, text)) for text in ("Ǟ", "Ȫ", "Ǖ")
}


def check_marks(font, points):
    # Check CSS inputs, excluding selectors carried internally for UVS.
    if any(unicodedata.category(chr(cp)).startswith("M") for cp in points):
        assert "GDEF" in font, font.reader.file.name
        classes = font["GDEF"].table.GlyphClassDef
        assert classes and 3 in classes.classDefs.values(), font.reader.file.name


def selectors(font):
    return {(cp, vs) for table in font["cmap"].tables
            for vs, pairs in getattr(table, "uvsDict", {}).items() for cp, _ in pairs}


def vertical(font, cp, mode="vert"):
    buf = hb.Buffer()
    buf.add_codepoints([cp])
    buf.direction, buf.script, buf.language = "ttb", "hani", "ja"
    hb.shape(font, buf, {"vert": True, "vrt2": True, mode: True})
    return [(font.get_glyph_name(g.codepoint), p.x_offset, p.y_offset, p.y_advance)
            for g, p in zip(buf.glyph_infos, buf.glyph_positions, strict=True)]


def cluster(font, sequence, direction):
    buf = hb.Buffer()
    buf.add_codepoints(list(sequence))
    buf.guess_segment_properties()
    buf.direction = direction
    hb.shape(font, buf, {"ccmp": True})
    return [(font.get_glyph_name(g.codepoint), p.x_advance, p.y_advance, p.x_offset, p.y_offset)
            for g, p in zip(buf.glyph_infos, buf.glyph_positions, strict=True)]


def verify(source=OUTPUT, dest=DEST):
    with TTFont(source) as full:
        supported = set(full.getBestCmap())
        expected = selectors(full)
        sequences = ccmp_sequences(full)
        kana = kana_pairs(full)
        assert len(kana) == 82
        rules = plan(supported, kana, spacing_codepoints(full))
    winner = {cp: index for index, (_, points) in enumerate(rules) for cp in points}
    assert set(winner) == supported
    for (base, mark), cp in kana.items():
        points = rules[winner[base]][1]
        assert mark in points and (cp is None or cp in points)

    css = (dest / "vf.css").read_bytes()
    lines = css.decode().splitlines()
    assert len(lines) == len(rules) == len(list(dest.glob("*.woff2"))) == 132
    original = hb.Font(hb.Face(source.read_bytes()))
    retained = set()
    other = set()
    errors = Counter()
    total = 0
    vertical_points = {cp for cp in supported if 0x3000 <= cp <= 0x30FF or 0xFF00 <= cp <= 0xFFEF}
    for i, (text, points) in enumerate(rules):
        path = dest / f"{i:03}.woff2"
        assert f'url("./{path.name}")' in lines[i] and f"unicode-range:{text};" in lines[i]
        total += path.stat().st_size
        with TTFont(path) as font:
            check_marks(font, points)
            assert points <= font.getBestCmap().keys()
            retained.update(selectors(font))
            data = BytesIO()
            font.flavor = None
            font.save(data)
            part = hb.Font(hb.Face(data.getvalue()))
        selected = [cp for cp in points if winner[cp] == i]
        clusters = [seq for seq in sequences.keys() | kana.keys() if set(seq) <= points]
        if ord("x") in selected:
            clusters.append((ord("x"), 0x304))
        pairs = [(original.get_nominal_glyph(cp), part.get_nominal_glyph(cp)) for cp in selected]
        for w, size in product(range(100, 801, 100), (8, 14, 32)):
            for face in (original, part):
                face.set_variations({"wght": w, "opsz": size, PUNCTUATION_AXIS: 83})
            for seq, direction in product(clusters, ("ltr", "ttb")):
                ref = cluster(original, seq, direction)
                got = cluster(part, seq, direction)
                if got != ref:
                    assert seq in KNOWN_DIFFERENCES, (i, seq, direction, w, size, ref, got)
                    other.add(seq)
            for a, b in pairs:
                errors["width"] += original.get_glyph_h_advance(a) != part.get_glyph_h_advance(b)
                errors["bounds"] += original.get_glyph_extents(a) != part.get_glyph_extents(b)
            for y in (50, 83, 100):
                for face in (original, part):
                    face.set_variations({"wght": w, "opsz": size, PUNCTUATION_AXIS: y})
                for cp, mode in product(vertical_points.intersection(selected), ("vert", "vhal", "ss09")):
                    errors["vertical"] += vertical(original, cp, mode) != vertical(part, cp, mode)
    print("ccmp sequences", len(sequences), "differing non-kana", sorted(other))
    print("woff2", total, "css", len(css), "gzip", len(gzip.compress(css, compresslevel=9)))
    print("codepoints", len(supported), "vertical", len(vertical_points),
          "UVS", len(retained), "missing", len(expected - retained), errors)
    assert expected == retained and not any(errors.values())


if __name__ == "__main__":
    verify()
