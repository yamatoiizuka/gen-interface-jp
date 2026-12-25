# Gen Interface JP variable fonts

## Build and use

The site uses the Micro font at 2048 UPM. Static and variable builds share Japanese
spacing and geometry functions. The Latin outlines, advances and kerning
come from all eight named InterVariable weights at opsz 14 and 32.

From the repository root, with the bundled vendor fonts and project runtimes:

```sh
uv sync --frozen --extra dev
npm ci --prefix site
make preview
.venv/bin/python -m pytest -q
```

`make preview` builds the static TTFs and the variable site. For only the
variable CSS and slices, run `make variable-webfont`. With Micro already built,
`PYTHONPATH=src .venv/bin/python -m webfont.variable --jobs 6`
regenerates just the slices. These commands do not publish anything.

Keep `dist/variable/micro/webfont/vf.css` and its numbered siblings together.
Vite copies this set to `site/dist/variable/`. Use the stylesheet once and
let the browser fetch slices as needed.

```css
@import "./variable/vf.css";

body {
  font-family: "Gen Interface JP VF", sans-serif;
  font-weight: 400;
  font-optical-sizing: none;
  font-variation-settings: "opsz" 14, "YAKU" 83;
}
```

| Axis | Range | Default | Effect |
| --- | --- | ---: | --- |
| wght | 100–800 | 100 | Eight Japanese avar knots, shared clamping for both scripts |
| opsz | 8–32 | 14 | Extra Japanese tracking below 14, Display at 32 |
| YAKU | 50–100 | 83 | Half to full width for 42 punctuation characters |

Leave ss09 off to adjust punctuation with YAKU. The six symbols 〒＃＄＆＊￥
keep Gen spacing. The static CDN package and the local variable site assets
have independent distribution paths.

The default PostScript name is `GenInterfaceJPVariable-Thin`. STAT still
marks Regular as standard. CoreText opens the file at Thin and selects
400 via the Regular descriptor. It lists the eight weights in ascending
order, then the same eight Display styles. The full name ends in “Thin
Regular” in both cases on the tested Mac. Check the variation coordinates
or outlines to distinguish them. At 2048 pt CoreText auto-selects opsz 32.
Reading explicitly requests 400 / 14 / 83.

## Static compatibility and vertical layout

Standalone `make font` transforms floating Noto outlines at each named
weight and rounds each coordinate once (maximum error 0.5 units).
The variable build uses the same functions for its direct masters.
It stores rounded Thin and a single delta to Black, including vertical
origins. Advances retain all eight samples. Display translates the rounded
Normal outlines by an integer to avoid per-point interaction deltas.

Against 0.8.1 the static faces retain all advances, Latin outlines and layout
tables. The changed tables are glyf, loca, hmtx, vmtx, head and, in some
faces, hhea and vhea. Head flags change from 1 to 3. Compare old x as
`x − xMin + lsb`. The counts at maximum absolute differences 0, 1, 2 and
3 are 516, 167,172, 92,487 and 5,329 for nonempty Japanese glyphs.
Vertical origin differences of 0, 1 and 2 occur 146,650, 115,794 and 3,204
times including empty slots.

An existing Latin composite issue affects upright Latin in vertical text.
  With `USE_MY_METRICS`, HarfBuzz can take the vertical origin from a
  component. At either weight endpoint, 1,218 composites differ between
  the variable HarfBuzz origin and the static table value (yMax plus top
  bearing). This is not a count of rendered mismatches between engines.
  HarfBuzz can also apply component metrics to static fonts.

## Output sizes

Local clean build on 2026-12-25. The first three rows each use
`GenInterfaceJP-VF` under `dist/variable/`. Sizes are in bytes.

| Directory | TTF | WOFF2 |
| --- | ---: | ---: |
| two-axis | 13,496,984 | 5,682,264 |
| yaku | 13,666,248 | 5,688,560 |
| micro | 13,850,388 | 5,718,372 |
| micro/webfont (132 files) | | 8,981,688 |

The slices save 1,946,288 bytes (17.8%) over the Regular-default build.
They cost 721,928 bytes more than the old 8,259,760-byte delivery (+8.7%). CSS adds 103,303 bytes (30,678 gzip level 9). The total covers
all slices, not the transfer cost of a particular page. Timestamp and
encoder differences may change compressed sizes between builds.

The first 120 rules use the repository's Google Japanese snapshot. Cyrillic,
Vietnamese, Latin Extended and Latin follow in that order. Eight additional
rules cover the remaining characters. Preserve overlaps and order because
the last matching rule wins. Internal X, o and combining marks used for
rasterization and layout do not widen the CSS ranges.

## Shaping details

Micro extends the existing tracking classes to 24 composed kana and eight
punctuation variants (+27 at opsz 8), and to the 48 horizontal ss09 forms
(+40). Vertical alternates keep Normal vertical spacing below 14.
Browsers pick a face by unicode-range before shaping and draw a cluster
from one face, so ccmp only composes inputs that share a range. Google's
ranges separate ㇷ (U+31F7, rule 053) from U+309A (rule 119), and Chromium
falls back for ㇷ゚. Rule 053 therefore also lists U+309A, the one departure
from Google's ranges; a kana whose dakuten or handakuten lives in another
slice takes the mark into its own. Chromium then renders ㇷ゚ pixel-identical
to the full font in both directions. The other 23 composed kana already
share rule 119. Of the 608 ccmp inputs, 475 Latin and symbol sequences
remain split across ranges, as in the static web fonts. In five sequences
that do share a range (Ä Ö Ü + U+0304, ÷ + U+20DD / U+20DE) the slice
composes through Inter's ccmp, which the full font does not reach. Keeping a GDEF mark class preserves the full font’s
behavior, including the existing one-em vertical advance of some combining
marks such as U+0304 in x̄.

Between knots HarfBuzz and fontTools can differ by one unit of advance due
to normalized coordinate quantization. Independently rounded GPOS and
advance values can also make halt differ by one unit at intermediate YAKU.
In vertical text YAKU can move ink horizontally, by 104 units for U+FF40
between 50 and 100 at 400 / 14.

## Verification

```sh
export PYTHONPATH=src
.venv/bin/python scripts/verify_vertical.py
.venv/bin/python scripts/verify_subsets.py
.venv/bin/python scripts/verify_inter_masters.py
.venv/bin/python scripts/verify_coretext.py
.venv/bin/python scripts/verify_coretext.py --micro
```

The last two checks require macOS and Swift. The archived-build comparisons
are documented in the [master design](VARIABLE_MASTER_DESIGN.ja.md).

- The maximum shape error against unrounded Noto is 0.9846 units after
  removing Display’s integer translation. Relative to the unrounded Display
  position, the maximum is 1.42 units.
  Normal matches static at both endpoints. At intermediate weights and
  in Display, rounded coordinates differ by at most one unit.
- At the 16 named locations all 265,936 Japanese advance pairs match.
  In each of two-axis, YAKU and Micro, vertical origin differences of
  0, 1 and 2 occur 263,616, 2,308 and 12 times. All body glyphs match.
  Outside this set the static fonts retain unscaled top bearings. The
  highest point switches in U+FB01 and U+FB03, so the linear origin
  differs by two units at 400, 500 and 600. HarfBuzz matched glyph IDs
  on 16,141 codepoints with vert, vert + vhal and vert + ss09. Each
  feature combination gave 257,654, 590 and 12 y offsets at differences
  of 0, 1 and 2. See the [weight breakdown](VARIABLE_MASTER_DESIGN.ja.md).
- Latin outlines, widths and kerning match the direct Inter grid.
  Compared with the official static Inter sources in 0.8.1, 34 horizontal
  advances differ by one unit, as before the merge. All vertical advances match.
- At all eight weights, opsz 8, 14 and 32 and YAKU 83, HarfBuzz matched
  full Micro advances and glyph extents for 18,916 codepoints in the
  effective CSS slices. All 13,416 variation selector mappings survived.
  Every slice has vhea, vmtx, VVAR and BASE. Vertical offsets and advances
  matched for 472 kana, punctuation and width variants.
- Slice 123 matched the full font's kerning adjustments for 2,704 Latin
  letter pairs at those 24 locations. Pair positioning still depends on the
  browser using one font run. For example, Latin T and Vietnamese ă can
  resolve to different slices.
- The two-axis and Micro fonts clamp at both ends. Tests compare wght 50
  to 100 and 900 to 800. With halt on, the advance of 。 stays at 1,073,
  1,033 and 947 units respectively at opsz 8, 14 and 32 across all eight
  weights and YAKU 50, 83 and 100.
- CoreText and HarfBuzz traced 東国あの、鬱・AaHg& with the same path
  commands. The table gives maximum absolute differences in font units
  across both fonts at their optical endpoints and at 14. CoreText returns
  fractional advances and the HarfBuzz advance API returns integers.

| wght | Path coordinates including controls | Advance |
| ---: | ---: | ---: |
| 50, 100 | 0 | 0 |
| 200, 300, 500, 600 | 0.0078125 | 0 |
| 250 | 0.0078125 | 0.5 at opsz 8 or 14, 0 at 32 |
| 400 | 0.03125 | 0.017945 |
| 700 | 0.03125 | 0.020686 |
| 800, 900 | 0 | 0 |

These measurements leave small intermediate differences. They do not test
browser rasterization. Check the site in macOS Chrome before release,
especially punctuation, mixed-script text and cross-slice pairs.
