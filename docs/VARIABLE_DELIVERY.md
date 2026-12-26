# Gen Interface JP variable fonts

[日本語](VARIABLE_DELIVERY.ja.md)

## Build and use

Variable subsets use Micro at 2048 UPM. Static and variable builds share Japanese
spacing and geometry functions. The Latin outlines, advances and kerning
come from all eight named InterVariable weights at opsz 14 and 32.

From the repository root, with the bundled vendor fonts and project runtimes:

```sh
uv sync --frozen --extra dev
(cd site && npm ci && npm run lint)
make preview
PYTHONPATH=src uv run --frozen --extra dev pytest
```

Pages runs the steps above. `make preview` builds the static TTFs and runs
`make site`, which builds the variable web fonts and bundles them under
`site/dist/variable/`. Reading and Web Fonts load static fonts from jsDelivr
and use the bundled subsets in Variable mode.

For all three variable fonts run `make variable`. To include Micro CSS and slices run `make variable-webfont`. With Micro already built,
`PYTHONPATH=src .venv/bin/python -m webfont.variable --jobs 6`
regenerates just the slices. These commands do not publish anything.

Keep `dist/variable/micro/webfont/vf.css` and its numbered siblings together.
Serve this directory at `./variable/` for the example below. Use the stylesheet once and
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
| YAKU | 50–100 | 83 | 42 horizontal characters and 44 vertical glyphs |

Leave ss09 off to adjust punctuation with YAKU. The six symbols 〒＃＄＆＊￥
keep Gen spacing. The static CDN package and the variable subsets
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

Against the PR #44 static build (baker 0.4.12) the static faces retain horizontal advances and Latin outlines.
GPOS and vertical ss09 adjustments also match. The changed tables are glyf, loca, hmtx, vmtx, head and, in some
faces, hhea and vhea. Head flags change from 1 to 3. Compare old x as
`x − xMin + lsb`. The counts at maximum absolute differences 0, 1, 2 and
3 are 446, 169,907, 88,454 and 6,697 for nonempty Japanese glyphs.
Vertical origin differences of 0, 1 and 2 occur 146,650, 115,794 and 3,204
times including empty slots.

All 16 direct masters use the same baker merge as static builds. The
two-axis VF retains the merged GSUB and combines GPOS variations with
149 marks and two mark sets in GDEF. The Inter source has no separate
mark attachment class definition. Vertical advances and origins agree
with the static faces for all Inter glyphs at the grid locations. A
different outline maximum can still give a different top bearing.

## Output sizes

Local build on 2026-12-26. The first three rows each use
`GenInterfaceJP-VF` under `dist/variable/`. Sizes are in bytes.

| Directory | TTF | WOFF2 |
| --- | ---: | ---: |
| two-axis | 13,401,436 | 5,646,628 |
| yaku | 13,571,592 | 5,652,596 |
| micro | 13,755,780 | 5,679,440 |
| micro/webfont (132 files) | | 8,861,168 |

The slices save 2,066,808 bytes (18.9%) over the Regular-default build.
They cost 601,408 bytes more than the old 8,259,760-byte delivery (+7.3%). CSS adds 103,351 bytes (30,688 gzip level 9). The total covers
all slices, not the transfer cost of a particular page. Timestamp and
encoder differences may change compressed sizes between builds.

The first 120 rules use the repository's Google Japanese snapshot. Cyrillic,
Vietnamese, Latin Extended and Latin follow in that order. Eight additional
rules cover the remaining characters. Preserve overlaps and order because
the last matching rule wins. Internal X, o and combining marks used for
rasterization and layout do not widen the CSS ranges.

## Shaping details

Micro follows ss09 substitutions from tracked glyphs. At opsz 8 the eight
punctuation variants, four of their ss09 alternates and 24 GSUB kana gain
27 units. The 48 ordinary ss09 forms and 58 canonically composed kana gain
40. Vertical advances stay unchanged below 14.

For all 82 single-glyph kana inputs, the base face includes the combining
mark and any encoded composition in both WOFF2 and unicode-range. Chromium
filters cmap lookups even during shaping. Rule 053 adds U+309A, 061 adds
U+3099 and U+30F9, and 119 adds U+3094, U+30F7, U+30F8 and U+30FA.
401 supported codepoints now occur in multiple rules. Five direct inputs
move from 054 to 061 (ヹ) or 119 (ゔ, ヷ, ヸ, ヺ). Both isolated marks
still resolve to 119. All 14 faces serving combining marks retain a GDEF
mark class. In Chromium 156
the distributed CSS matched full Micro pixel for pixel for 82 decomposed
inputs and 58 direct inputs at 100/400/800 × 8/14/32 in both directions
(YAKU 83, 80 px, 2,520 comparisons).

Of 608 ccmp inputs, 475 remain split. The verifier allows three specific
differences among the sequences tested within one face. In the full font
Unicode normalization correctly composes Ä, Ö and Ü plus macron to Ǟ, Ȫ
and Ǖ. Slice 123 lacks these glyphs. For ÷ plus U+20DD or U+20DE both
the full font and slice now compose correctly. Combining marks such as
U+0304 in x̄ have zero vertical advance.

Between knots HarfBuzz and fontTools can differ by one unit of advance due
to normalized coordinate quantization. Independently rounded GPOS and
advance values can also make halt differ by one unit at intermediate YAKU.
In vertical text YAKU can move ink horizontally, by 104 units for U+FF40
between 50 and 100 at 400 / 14.

### Vertical YAKU

Static faces use full vertical advances. For the 44 glyphs covered by
`vhal` and their `vert` mappings, YAKU and Micro scale the 1894-unit body
and retain optical tracking. The advance is `1894 × YAKU / 100 + T`.
At 50 / 83 / 100 this gives 964 / 1589 / 1911 at opsz 8 and 14 (T = 17)
and 947 / 1572 / 1894 at 32 (T = 0). The five 2048-unit marks including
U+2027 also lose up to 947 units, giving 1101 / 1726 / 2048.

Multiply both static `vhal` adjustments by `(100 − YAKU) / 50`. At the
default 83, the horizontal rounding helper and scale of 0.34 give a
322-unit cut. Opening marks move up 322 units, closing marks and stops
stay put, and centered marks move up 161. The default is baked into
`vmtx`. GPOS `vert` interpolates differences on either side of YAKU 83.
Optical tracking stays in `vmtx` and VVAR. Neither VVAR nor vertical gvar
phantoms depend on YAKU. The `vhal` lookup supplies the remaining cut,
including when Chromium selects a glyph for `text-spacing-trim`. The
`ss09` copies already carry the static adjustments.

Vertical coverage follows static `vhal`. Only horizontal YAKU affects
！？；＂＇＾｀. Only vertical YAKU affects U+2027, U+2329/U+232A, U+FF5C
and the covered vertical forms in U+FE10–FE48. With `vert` off, the
unsubstituted ・ keeps an advance of 1589 at opsz 14 across YAKU.

In the YAKU and Micro builds, `vhal` assumes GPOS `vert` has already adjusted the default.
Without it, the residual alone misses half height away from 83.
The two lookups round separately. At 66.5 HarfBuzz can differ from
static `vhal` by one unit in both advance and vertical position
(965 instead of 964 for （ at 400/14). The two lookups share the same
negative and positive YAKU regions in GDEF.

In Playwright WebKit 27.2 on macOS, `font-feature-settings: "vhal"`
did not change the painted positions in **either** static Regular or Micro.
At 100 CSS px, wght 400, opsz 14 and device scale 2, the first and fourth
（ started at 63 and 343 px in static, 48 and 280.5 px in Micro at YAKU
50, 83 and 100. The following あ in （あ also stayed put. WebKit did not
support `text-spacing-trim: trim-start`. Plan for fixed 83% vertical
spacing in Safari with Micro, without explicit or line-start trimming.
This test used Playwright, not a Safari device. Horizontal `vhal` is unsupported.

Chromium 156 selected different marks with `trim-start` in （東）、東。「東」・東.
At 100 px, wght 400 and opsz 8, 14 or 32, the initial （ and closing 」
trimmed from 50.1 through 75.0. At 75.1 through 100, ） and 「 also
trimmed (0.1 steps). At 50 the marks are already half height.
This boundary depends on the text and browser.

At 100 px, wght 400 and opsz 14, Chromium 156 advances （ by 47.078,
77.594 and 93.313 px at 50, 83 and 100. WebKit paints the same four
repeated glyphs at all three settings (77.590 px per cell), even with
`vhal`. WebKit also handles `ss09` inconsistently. Chromium chooses which
punctuation to trim based on context and width. In Chromium, specify `vhal` explicitly
to request every covered glyph. After baking the default cut, recheck
component metrics with the same helper used for ss09. U+2027 now uses
its own adjusted origin, so vhal and ss09 both yield y_offset −1295.

### Vertical browser measurements

Chromium centers upright glyphs using half the default horizontal advance.
For the eight YAKU glyphs without an existing vertical substitution, `vert`
and `vrt2` select copies with fixed width and averaged horizontal phantom
deltas. Across 42 characters at 27 locations, the maximum left-edge error
against pinned instances fell from 19 to 2 px at 100 px in Chromium 156.
WebKit 27.2 changed by at most 1 px and HarfBuzz by at most one font unit.

Chromium on macOS still uses the default vertical top bearing and advance.
At 100 px and 400/14, upright i and j sit 2.75 px below HarfBuzz,
Ä sits 3 px below and é agrees. At the Thin default the four vertical
centers agree within 0.25 px. At 100 px, 東 starts about 1.2 px too low at wght 400 and 2.4 px too low
at 800. At opsz 32 and YAKU 100, （ advances 93.3125 px instead of 92.484375 px
(+0.83 px per character). At 32, both `vhal` and `ss09` give 47.078 px. HarfBuzz gives 46.240 px for both. The browser
uses the default 1911-unit cell for the original and 964 for its copy.
Noto Sans JP Variable shows the same top-bearing
issue. WebKit and HarfBuzz follow the underlying optical metrics. Use static instances
for precise vertical placement. See the [controlled tests](VARIABLE_MASTER_DESIGN.ja.md#ブラウザの縦組み).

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

- The maximum shape error against unrounded Noto is 0.9826 units after
  removing Display’s integer translation. Relative to the unrounded Display
  position, the maximum is 1.3986 units.
  Normal matches static at both endpoints. At intermediate weights and
  in Display, rounded coordinates differ by at most one unit.
- After reversing the baked 83% adjustment at the 16 named locations, all 265,936 Japanese advance pairs match.
  In each of two-axis, YAKU and Micro, vertical origin differences of
  0, 1 and 2 occur 263,616, 2,308 and 12 times. All body glyphs match.
  Outside this set the static fonts retain unscaled top bearings. The
  highest point switches in U+FB01 and U+FB03, so the linear origin
  differs by two units at 400, 500 and 600. HarfBuzz matched glyphs (mapping vertical copies back to their sources)
  at 83 on 16,141 codepoints with vert, vert + vhal and vert + ss09. Each
  feature combination, after removing the intended shift, gave 257,654, 590 and 12 y offsets at differences
  of 0, 1 and 2. See the [weight breakdown](VARIABLE_MASTER_DESIGN.ja.md).
- Latin outlines, widths and kerning match the direct Inter grid.
  Compared with the official static Inter sources in 0.8.1, 34 horizontal
  advances differ by one unit, as before the merge. Vertical advances match the rebuilt static faces at full spacing.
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
browser rasterization. Check a page using the variable CSS in macOS Chrome before release,
especially punctuation, mixed-script text and cross-slice pairs.
