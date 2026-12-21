"""Build a separate, offline set of variable web fonts for the draft."""

import argparse
from concurrent.futures import ProcessPoolExecutor

from fontTools import subset
from fontTools.ttLib import TTFont

from font.variable_inter import OUTPUT

from . import build as web

DEST = OUTPUT.parent / "webfont"

# Noto Sans JP v57, following the 120 Japanese ranges in the CSS response.
# Keep the overlaps. Later rules have priority, notably Latin for ASCII.
SCRIPT_RANGES = (
    # Cyrillic
    "U+0301, U+0400-045F, U+0490-0491, U+04B0-04B1, U+2116",
    # Vietnamese
    "U+0102-0103, U+0110-0111, U+0128-0129, U+0168-0169, U+01A0-01A1, U+01AF-01B0, U+0300-0301, U+0303-0304, U+0308-0309, U+0323, U+0329, U+1EA0-1EF9, U+20AB",
    # Latin Extended
    "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF",
    # Latin
    "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD",
)


def parse_range(text):
    result = set()
    for term in text.split(", "):
        ends = term.removeprefix("U+").split("-")
        result.update(range(int(ends[0], 16), int(ends[-1], 16) + 1))
    return result


def plan(supported):
    japanese = web.parse_slicing_strategy(web.DEFAULT_GOOGLE_JAPANESE_SLICE)
    if len(japanese) != 120:
        raise ValueError("Review the Noto v57 range mapping before changing slices")
    rules = []
    for points in japanese:
        ranges = [
            f"U+{a:x}" if a == b else f"U+{a:x}-{b:x}"
            for a, b in web.merge_codepoints_to_ranges(points)
        ]
        rules.append((", ".join(ranges), points & supported))
    for text in SCRIPT_RANGES:
        rules.append((text, parse_range(text) & supported))
    remaining = supported.difference(*(points for _, points in rules))
    for chunk in web._chunk_evenly(sorted(remaining), 8):
        if chunk:
            rules.append((web.format_unicode_range(chunk), set(chunk)))
    return rules


def write_subset(task):
    source, path, points, selectors = task
    # X and o preserve macOS rasterization. Keep a GDEF mark class in
    # the two slices containing combining tone marks and kana diacritics.
    internal = {ord("X"), ord("o")}
    if points.intersection({0x302A, 0x302B, 0x302C, 0x302D, 0x3099, 0x309A}):
        internal.add(0x301)
    opts = web._subset_options()
    opts.glyph_names = True
    font = subset.load_font(str(source), opts)
    worker = subset.Subsetter(options=opts)
    worker.populate(unicodes=sorted(points | internal | selectors))
    worker.subset(font)
    subset.save_font(font, str(path), opts)
    return path.stat().st_size


def build(jobs=4, source=OUTPUT):
    dest = source.parent / "webfont"
    with TTFont(source) as font:
        rules = plan(set(font.getBestCmap()))
        selectors = {
            u for table in font["cmap"].tables for u in getattr(table, "uvsDict", {})
        }
    dest.mkdir(parents=True, exist_ok=True)
    tasks = []
    css = []
    for index, (text, points) in enumerate(rules):
        if not points:
            continue
        path = dest / f"{index:03}.woff2"
        tasks.append((source, path, points, selectors))
        css.append(
            web.font_face_css_minified(
                "Gen Interface JP VF", "100 800", f"./{path.name}", text
            )
        )
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        total = sum(pool.map(write_subset, tasks))
    (dest / "vf.css").write_text("\n".join(css), encoding="utf-8")
    print(dest, len(tasks), total)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=4)
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument("--micro", action="store_true", help="Use YAKU with opsz 10–32")
    profile.add_argument("--yaku", action="store_true", help="Use the three-axis prototype")
    args = parser.parse_args()
    source = OUTPUT
    if args.micro:
        from font.variable_micro import OUTPUT as source
    elif args.yaku:
        from font.variable_yaku import OUTPUT as source
    build(args.jobs, source)
