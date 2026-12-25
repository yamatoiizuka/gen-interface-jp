"""Compare make font outputs with a saved 0.8.1 dist/ttf tree."""
import argparse
from copy import deepcopy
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
    _glyphs_for_codepoints, _is_kana_or_punct, _reverse_cmap, _vertical_body_glyphs,
)
from font.proportional import _read_palt, _read_single_pos_feature


# Pin integer metric shifts independently of the intermediate metrics. At 2048 UPM,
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


def vendor_palt(vf):
    """Read the vendor's single baseline ExtensionPos lookup without build helpers."""
    table = vf["GPOS"].table
    feature, = (r.Feature for r in table.FeatureList.FeatureRecord if r.FeatureTag == "palt")
    index, = feature.LookupListIndex
    lookup = table.LookupList.Lookup[index]
    assert lookup.LookupType == 9
    result = {}
    for extension in lookup.SubTable:
        assert extension.ExtensionLookupType == 1
        sub = extension.ExtSubTable
        names = sub.Coverage.glyphs
        assert sub.Format in (1, 2)
        values = [sub.Value] * len(names) if sub.Format == 1 else sub.Value
        for name, value in zip(names, values, strict=True):
            assert name not in result
            result[name] = (getattr(value, "XPlacement", 0), getattr(value, "XAdvance", 0))
    return result


def reference_shifts(vf, prop, family, palt):
    """Reconstruct fractional placement from vendor GPOS and design settings."""
    reduced = _glyphs_for_codepoints(prop, family["runtimePalt"])
    ignored = _glyphs_for_codepoints(prop, family["trackingIgnore"])
    reverse = _reverse_cmap(prop)
    cmap = prop.getBestCmap()
    spacing = Counter()
    for char, (left, _) in family["glyphSpacing"].items():
        spacing[cmap[ord(char) if isinstance(char, str) else char]] += left
    shifts = {}
    for gid, name in enumerate(prop.getGlyphOrder()):
        source = vf.getBestCmap()[0x30FB] if name == "uni30FB" else vf.getGlyphName(gid)
        placement = palt.get(source, (0, 0))[0]
        if name in reduced:
            placement *= 0.34
        if prop["hmtx"][name][0]:
            placement += spacing[name]
            if name not in ignored:
                key = "trackingKana" if _is_kana_or_punct(name, reverse) else "tracking"
                placement += family[key] / 2
        shifts[name] = 2.048 * placement
    return shifts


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


def check_vhal(old, new):
    before, after = [_read_single_pos_feature(f, "vhal", "YPlacement", "YAdvance")
                     for f in (old, new)]
    assert before.keys() == after.keys()
    changes = {}
    for name, (y, advance) in before.items():
        height, top = new["vmtx"][name]
        cut = height - height // 2
        shift = 0 if not y else cut if y == -advance else (height + 2) // 4
        assert after[name] == (shift, -cut)
        assert new["vmtx"][name + ".ss09"] == (height // 2, top - shift)
        changes[name] = shift - y, -cut - advance
    # Compare all remaining positioning data after normalizing this lookup.
    original, current = [f["GPOS"] for f in (old, new)]
    normalized = deepcopy(current)
    index, = {i for r in normalized.table.FeatureList.FeatureRecord if r.FeatureTag == "vhal"
              for i in r.Feature.LookupListIndex}
    normalized.table.LookupList.Lookup[index] = original.table.LookupList.Lookup[index]
    assert normalized.compile(new) == original.compile(old)
    return changes


def check_shaping(paths, old, new, counts, errors, changes):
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
                        expected = advance_delta = 0
                        if direction == "ttb":
                            offsets[dy] += 1
                            expected = origin(old, name) - origin(new, name)
                            if enabled and tag == "vhal" and name in changes:
                                shift, advance_delta = changes[name]
                                expected += shift
                            elif name.endswith(".ss09"):
                                advance_delta = changes.get(name[:-5], (0, 0))[1]
                                # Until #44, HB reads the component origin for U+2027.
                                if name == "uni2027.ss09":
                                    before, after = [f.get_glyph_v_origin(left[0])[1] for f in fonts]
                                    expected = before - after
                        if (left[:3] != right[:3] or left[4] != right[4]
                                or right[3] != left[3] - advance_delta or dy != expected):
                            errors["shape_" + direction] += 1
    return offsets


def compare(task):
    root, strict_head, key, weight, label, axis = task
    family = FAMILIES[key]
    path = Path(_final_ttf_path(family, label))
    paths = root / path.relative_to(DIST_TTF), path
    old, new = map(TTFont, paths)
    assert old.getGlyphOrder() == new.getGlyphOrder()
    changes = check_vhal(old, new)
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
        elif tag not in {"glyf", "loca", "hmtx", "vmtx", "GPOS"}:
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
    palt = vendor_palt(vf)
    if palt != _read_palt(vf):
        errors["baseline_palt"] += 1
    fractional = reference_shifts(vf, prop, family, palt)
    latin = {
        cmap[cp] for cp in inter.getBestCmap().keys() - parse_codepoint_list(SUB_EXCLUDE_CODEPOINTS)
    }
    ligatures = {new.getBestCmap()[cp] for cp in range(0xFB00, 0xFB05)}
    body = _vertical_body_glyphs(old)
    positions, origins, counts = Counter(), Counter(), Counter()
    maximum = top_error = old_maximum = shift_delta = 0
    if strict_head:
        # Interleaved advance/LSB pairs are followed by LSBs only.
        end = 4 * old["hhea"].numberOfHMetrics
        for byte in (0, 1):
            if old.reader["hmtx"][byte:end:4] != new.reader["hmtx"][byte:end:4]:
                errors["advance_bytes"] += 1
        for tag in set(changed) - {"glyf", "loca", "head", "hhea", "hmtx", "vmtx", "GPOS"}:
            errors[tag] += 1
        raw = [f.reader["glyf"] for f in (old, new)]
    for name in old.getGlyphOrder():
        base = name.removesuffix(".ss09")
        shift, advance = changes.get(base, (0, 0)) if base != name else (0, 0)
        for tag in ("hmtx", "vmtx"):
            if old[tag][name][0] + (advance if tag == "vmtx" else 0) != new[tag][name][0]:
                errors[tag] += 1
        a, b = old["glyf"][name], new["glyf"][name]
        prop_name = base.removesuffix(".orig")
        if base in latin or prop_name not in prop["glyf"]:
            if strict_head:
                gid = old.getGlyphID(name)
                left, right = (data[slice(*f["loca"].locations[gid:gid + 2])]
                               for data, f in zip(raw, (old, new), strict=True))
                if left != right:
                    errors["other_bytes"] += 1
            counts["other"] += 1
            before = a.getCoordinates(old["glyf"])
            counts["other_points"] += len(before[0])
            if (before != b.getCoordinates(new["glyf"])
                    or old["hmtx"][name] != new["hmtx"][name]
                    or old["vmtx"][name][1] - shift != new["vmtx"][name][1]):
                errors["other"] += 1
            continue
        counts["noto"] += 1
        if name in ligatures:
            counts["noto_ligatures_U+FB00-FB04"] += 1
        xmin = min((x for x, _ in getattr(b, "coordinates", ())), default=0)
        if xmin != new["hmtx"][name][1]:
            errors["lsb"] += 1
        # Bounds from accumulated rounding in 0.8.1 (also the observed
        # maxima). These detect wrong glyphs or shifts independently of the
        # current intermediates. They are not targets for fitting geometry.
        origin_delta = abs(origin(new, name) + shift - origin(old, name))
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
        top_residual = origin(old, name) - origin(old, base) - shift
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
        shift = fractional[prop_name]
        metric_shift = prop["hmtx"][prop_name][1] - inst["hmtx"][source][1]
        shift_delta = max(shift_delta, 0.925 * abs(shift - metric_shift))
        residual = old["hmtx"][name][1] - old["hmtx"][base][1]
        left = old["hmtx"][name][1] - a.xMin
        distance = moved = 0
        counts["points"] += len(points)
        for (x, y), (ox, oy), (u, v) in zip(b.coordinates, a.coordinates, points, strict=True):
            dx, dy = abs(x - ox - left), abs(y - oy)
            if dx > 3 or dy > 1:
                errors["old_position"] += 1
            if strict_head and (dy or left):
                errors["head_position"] += 1
            moved += bool(dx or dy)
            distance = max(distance, dx, dy)
            exact_x = 0.925 * (2.048 * u + shift)
            exact_y = 1.8944 * v + 51
            error = max(abs(x - residual - exact_x), abs(y - exact_y))
            old_maximum = max(old_maximum, abs(ox + left - residual - exact_x), abs(oy - exact_y))
            maximum = max(maximum, error)
            if error > 0.5:
                errors["bound"] += 1
            if x != round(exact_x) + residual or y != round(exact_y):
                errors["point"] += 1
        counts["moved_points"] += moved
        counts["moved_glyphs"] += bool(distance)
        if name != base:
            counts["ss09_moved_points"] += moved
            counts["ss09_moved_glyphs"] += bool(distance)
        positions[distance] += 1
    if counts["noto_ligatures_U+FB00-FB04"] != 5:
        errors["ligature_source"] += 1
    offsets = check_shaping(paths, old, new, counts, errors, changes)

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
    return (key, weight, old_maximum, maximum, shift_delta, top_error, changed, fields, counts,
            positions, origins, offsets, errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--head", action="store_true", help="require pre-change PR #41 metrics and layout")
    parser.add_argument("--jobs", type=int, default=4, choices=range(1, 7))
    args = parser.parse_args()
    tasks = [(args.baseline, args.head, key, *row) for row in WEIGHTS for key in FAMILIES]
    totals = [Counter() for _ in range(5)]
    print("family weight oldMaxXY maxXY shiftDelta maxOrigin tables fields counts visible origins HB-dy errors")
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for result in pool.map(compare, tasks):
            for total, values in zip(totals, result[-5:], strict=True):
                total.update(values)
            print(*result[:-5], *(dict(sorted(c.items())) for c in result[-5:]), flush=True)
    print("total", *(dict(sorted(c.items())) for c in totals))
    return int(bool(totals[-1]))


if __name__ == "__main__":
    raise SystemExit(main())
