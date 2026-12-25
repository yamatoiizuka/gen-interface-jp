"""Compare make font outputs with a saved 0.8.1 dist/ttf tree."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import flagOverlapSimple
from merge_fonts import parse_codepoint_list

from font.build import (
    DIST_TTF, FAMILIES, INTER_VARIABLE, NOTO_VARIABLE, SUB_EXCLUDE_CODEPOINTS,
    WEIGHTS, _final_ttf_path, _noto_instance_path, _proportional_path,
    _vertical_body_glyphs,
)


# Pin shifts independently of the intermediate metrics. At 2048 UPM,
# round baseline palt first (then 34% for 「 and ・), add left glyphSpacing
# and half tracking (Normal: 46 kana/punctuation, 30 Han, 0 ignored).
#                 Normal  Display
REFERENCE_SHIFTS = {
    "あ": (  17,  -29),  # palt -14
    "ぁ": (-118, -164),  # palt -95, left +15
    "く": (-176, -222),  # palt -138, left +30
    "「": (-289, -335),  # palt -481
    "漢": (  30,    0),
    "─": (   0,    0),
    "・": (-128, -174),  # palt -250 from the shared U+2027 glyph
}


def origin(font, name):
    return getattr(font["glyf"][name], "yMax", 0) + font["vmtx"][name][1]


def shape(font, direction, features, text):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.direction = direction
    buf.language = "ja"
    buf.guess_segment_properties()
    hb.shape(font, buf, features)
    return [(g.codepoint, g.cluster, p.x_advance, p.y_advance, p.x_offset, p.y_offset)
            for g, p in zip(buf.glyph_infos, buf.glyph_positions, strict=True)]


def check_shaping(paths, old, new, counts, errors):
    fonts = [hb.Font(hb.Face(path.read_bytes())) for path in paths]
    samples = ("「あっ、くょ・カナ。」（漢字）【縦書き】！？￥：；　ＡＢ",
               "AVATAR To Wa 123", "日本語…‥‧・※①◎◯｀〜ー『テスト』")
    offsets = Counter()
    for direction, tags in (("ltr", ("kern", "palt", "halt", "ss09")),
                            ("ttb", ("vert", "vhal", "ss09"))):
        for tag in tags:
            for enabled in (False, True):
                for text in samples:
                    a, b = [shape(f, direction, {tag: enabled}, text) for f in fonts]
                    counts["hb_" + direction] += len(a)
                    for left, right in zip(a, b, strict=True):
                        name = old.getGlyphName(left[0])
                        dy = right[-1] - left[-1]
                        expected = 0
                        if direction == "ttb":
                            offsets[dy] += 1
                            expected = origin(old, name) - origin(new, name)
                        if left[:-1] != right[:-1] or dy != expected:
                            errors["shape_" + direction] += 1
    return offsets


def compare(task):
    root, key, weight, label, axis = task
    family = FAMILIES[key]
    path = Path(_final_ttf_path(family, label))
    paths = root / path.relative_to(DIST_TTF), path
    old, new = map(TTFont, paths)
    assert old.getGlyphOrder() == new.getGlyphOrder()
    errors = Counter()
    changed = sorted(tag for tag in set(old.reader.keys()) | set(new.reader.keys())
                     if tag not in old or tag not in new or old.reader[tag] != new.reader[tag])
    if new["head"].flags != 3:
        errors["head.flags"] += 1
    ranges = {
        "head": {"xMin", "xMax", "yMin", "yMax"},
        "hhea": {"minLeftSideBearing", "minRightSideBearing", "xMaxExtent"},
        "vhea": {"minTopSideBearing", "minBottomSideBearing", "yMaxExtent"},
    }
    allowed = dict(ranges)
    allowed["head"] = ranges["head"] | {"flags", "created", "modified", "checkSumAdjustment"}
    fields = {}
    for tag in changed:
        if tag in allowed:
            for k, v in vars(old[tag]).items():
                other = getattr(new[tag], k)
                if v != other:
                    fields[f"{tag}.{k}"] = (v, other)
                    if k not in allowed[tag]:
                        errors[f"{tag}.{k}"] += 1
        elif tag not in {"glyf", "loca", "hmtx", "vmtx"}:
            errors[tag] += 1

    # Independent reference: HarfBuzz avar normalization and fontTools'
    # glyph set interpolation, retaining fractional coordinates before draw().
    vf = TTFont(NOTO_VARIABLE)
    hbfont = hb.Font(hb.Face(Path(NOTO_VARIABLE).read_bytes()))
    hbfont.set_variations({"wght": axis})
    t, = hbfont.get_var_coords_normalized()
    glyphs = vf.getGlyphSet(location={"wght": t}, normalized=True)
    inst = TTFont(_noto_instance_path(label))
    prop = TTFont(_proportional_path(family, label))
    inter = TTFont(INTER_VARIABLE)
    cmap = old.getBestCmap()
    column = {"normal": 0, "display": 1}[key]
    for char, shifts in REFERENCE_SHIFTS.items():
        source = vf.getBestCmap()[ord(char)]
        actual = prop["hmtx"][cmap[ord(char)]][1] - inst["hmtx"][source][1]
        if actual != shifts[column]:
            errors[f"shift_{char}"] += 1
    latin = {
        cmap[cp] for cp in inter.getBestCmap().keys() - parse_codepoint_list(SUB_EXCLUDE_CODEPOINTS)
    }
    body = _vertical_body_glyphs(old)
    positions, origins, counts = Counter(), Counter(), Counter()
    maximum = top_error = 0
    for name in old.getGlyphOrder():
        for tag in ("hmtx", "vmtx"):
            if old[tag][name][0] != new[tag][name][0]:
                errors[tag] += 1
        a, b = old["glyf"][name], new["glyf"][name]
        base = name.removesuffix(".ss09")
        prop_name = base.removesuffix(".orig")
        if base in latin or prop_name not in prop["glyf"]:
            counts["other"] += 1
            before = a.getCoordinates(old["glyf"])
            counts["other_points"] += len(before[0])
            if (before != b.getCoordinates(new["glyf"])
                    or any(old[tag][name] != new[tag][name] for tag in ("hmtx", "vmtx"))):
                errors["other"] += 1
            continue
        counts["jp"] += 1
        if getattr(b, "xMin", 0) != new["hmtx"][name][1]:
            errors["lsb"] += 1
        # Bounds from accumulated rounding in 0.8.1 (also the observed
        # maxima). These detect wrong glyphs or shifts independently of the
        # current intermediates. They are not targets for fitting geometry.
        origin_delta = abs(origin(new, name) - origin(old, name))
        origins[origin_delta] += 1
        if origin_delta > 2:
            errors["old_origin"] += 1
        if getattr(a, "flags", ()) != getattr(b, "flags", ()):
            errors["flags"] += 1
        if getattr(a, "endPtsOfContours", ()) != getattr(b, "endPtsOfContours", ()):
            errors["endPtsOfContours"] += 1
        source = (vf.getBestCmap()[0x30FB] if prop_name == "uni30FB"
                  else vf.getGlyphName(prop.getGlyphID(prop_name)))
        reference = glyphs[source]._getGlyphInstance()
        points = getattr(reference, "coordinates", ())
        ymax = max((y for _, y in points), default=0)
        top = origin(vf, source)
        if base in body:
            exact_top = 1.8944 * top + 51
        else:
            exact_top = (1.8944 * ymax + 51 if a.numberOfContours else 0) + 2.048 * (top - ymax)
        # ss09 applies integer offsets after rounding the base geometry.
        top_residual = origin(old, name) - origin(old, base)
        actual_top = origin(new, name) - top_residual
        diff = abs(actual_top - exact_top)
        top_error = max(top_error, diff)
        if actual_top != round(exact_top):
            errors["origin"] += 1
        if not a.numberOfContours:
            if b.numberOfContours:
                errors["empty"] += 1
            continue
        if name != source:
            counts["renamed_or_alternate"] += 1
        if b.flags[0] & flagOverlapSimple:
            counts["overlap_simple"] += 1
        shift = prop["hmtx"][prop_name][1] - inst["hmtx"][source][1]
        residual = old["hmtx"][name][1] - old["hmtx"][base][1]
        left = old["hmtx"][name][1] - a.xMin
        distance = 0
        counts["points"] += len(points)
        for (x, y), (ox, oy), (u, v) in zip(b.coordinates, a.coordinates, points, strict=True):
            dx, dy = abs(x - ox - left), abs(y - oy)
            if dx > 3 or dy > 1:
                errors["old_position"] += 1
            distance = max(distance, dx, dy)
            exact_x = 0.925 * (2.048 * u + shift)
            exact_y = 1.8944 * v + 51
            error = max(abs(x - residual - exact_x), abs(y - exact_y))
            maximum = max(maximum, error)
            if x != round(exact_x) + residual or y != round(exact_y):
                errors["point"] += 1
        positions[distance] += 1
    offsets = check_shaping(paths, old, new, counts, errors)

    # maxp.recalc updates head bounds and flags in place. Check the saved
    # values above before running any of these recalculations.
    saved = {(tag, k): getattr(new[tag], k) for tag in ranges for k in ranges[tag]}
    for tag in ("maxp", "hhea", "vhea"):
        new[tag].recalc(new)
    for (tag, k), value in saved.items():
        if value != getattr(new[tag], k):
            errors[f"{tag}.{k}"] += 1

    for font in (old, new, vf, inst, prop, inter):
        font.close()
    return (key, weight, maximum, top_error, changed, fields, counts,
            positions, origins, offsets, errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--jobs", type=int, default=4, choices=range(1, 7))
    args = parser.parse_args()
    tasks = [(args.baseline, key, *row) for row in WEIGHTS for key in FAMILIES]
    totals = [Counter() for _ in range(5)]
    print("family weight maxXY maxOrigin tables fields counts visible origins HB-dy errors")
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for result in pool.map(compare, tasks):
            for total, values in zip(totals, result[-5:], strict=True):
                total.update(values)
            print(*result[:6], *(dict(sorted(c.items())) for c in result[-5:]), flush=True)
    print("total", *(dict(sorted(c.items())) for c in totals))
    return int(bool(totals[-1]))


if __name__ == "__main__":
    raise SystemExit(main())
