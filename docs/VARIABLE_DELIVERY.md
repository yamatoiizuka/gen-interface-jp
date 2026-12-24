# Gen Interface JP variable fonts

## Build and use

The site uses the Micro font at 2048 UPM. It shares adjusted Japanese
outlines with the static family. The Latin outlines, advances and kerning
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
`PYTHONPATH=src .venv/bin/python -m webfont.variable --micro --jobs 6`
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
| wght | 100–800 | 400 | Eight Japanese avar knots, shared clamping for both scripts |
| opsz | 8–32 | 14 | Extra Japanese tracking below 14, Display at 32 |
| YAKU | 50–100 | 83 | Half to full width for 42 punctuation characters |

Leave ss09 off to adjust punctuation with YAKU. The six symbols 〒＃＄＆＊￥
keep Gen spacing. The static CDN package and the local variable site assets
have independent distribution paths.

## Static compatibility and vertical layout

Japanese outlines use two endpoints. Horizontal advances retain all eight
named weights. At each optical size, the upper and lower phantom points
interpolate between weights 100, 400 and 800. This omits intermediate
rounding fluctuations in the direct fonts. Vertical advances stay unchanged.
Static export computes each top bearing from the instantiated origin and
the final outline, including alternates created during the merge.
Run `make masters` before individual `font.build` calls if the grid or
adjusted font is missing or stale.

Compared with 0.8.1, the static fonts retain advances and layout tables.
The following differences matter when checking a new build.

- Moving spacing into outlines changes `glyf`, `loca`, `hmtx`, `head` and
  horizontal extrema in `hhea`. The head flags change from 1 to 3. Normal
  xMax increases by 27–29 units. Empty glyphs with a 28-unit left bearing
  now have zero. OS/2 is unchanged.
- Japanese display positions differ by up to 3 units, exceeding the 2-unit
  target. Compare old x as `x − xMin + lsb`. Of the glyph instances at 3,
  outline rounding contributed 1 and bearing rounding 2 in 5,909 Normal and
  81 Display cases. The reverse split occurred in 520 and 815 cases.
  Outline differences include old double rounding and the new interpolation
  and integer Display shift.
- Top bearings in `vmtx` follow the new outlines. Minimum top and bottom
  bearings in `vhea` change by at most one unit. Compared with 0.8.1,
  the absolute Japanese vertical origin differences across 265,936 glyph
  instances are 0 for 166,342, 1 for 82,304, 2 for 17,000 and 3 for 290.
  Only the five intermediate weights differ. All vertical advances match.
- An existing Latin composite issue affects upright Latin in vertical text.
  With `USE_MY_METRICS`, HarfBuzz can take the vertical origin from a
  component. At either weight endpoint, 1,218 composites differ between
  the variable HarfBuzz origin and the static table value (yMax plus top
  bearing). This is not a count of rendered mismatches between engines.
  HarfBuzz can also apply component metrics to static fonts.

## Output sizes

Local clean build on 2026-12-24. The first three rows each use
`GenInterfaceJP-VF` under `dist/variable/`. Sizes are in bytes.

| Directory | TTF | WOFF2 |
| --- | ---: | ---: |
| two-axis | 16,330,852 | 7,589,132 |
| yaku | 16,500,212 | 7,594,476 |
| micro | 16,683,468 | 7,624,176 |
| micro/webfont (132 files) | | 10,927,976 |

All slices together cost 2,668,216 bytes more than the previous 8,259,760
(+32.3%). The three-point origin model saves 147,048 bytes over the
eight-point trial. CSS adds 103,295 bytes (30,675 gzip level 9). The total covers
all slices, not the transfer cost of a particular page. Timestamp and
encoder differences may change compressed sizes between builds.

The first 120 rules use the repository's Google Japanese snapshot. Cyrillic,
Vietnamese, Latin Extended and Latin follow in that order. Eight additional
rules cover the remaining characters. Preserve overlaps and order because
the last matching rule wins. Internal X, o and combining marks used for
rasterization and layout do not widen the CSS ranges.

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

- Across 16 named locations, Japanese vertical origins match the new
  static fonts for all 16,621 glyphs in two-axis, YAKU and Micro.
  HarfBuzz returned identical glyph IDs and y offsets on 16,141 codepoints
  with vert alone, vert plus vhal and vert plus ss09.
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
| 250 | 0.0078125 | 0.5 at opsz 8 or 14, 0 at 32 |
| 400 | 0 | 0 |
| 600 | 0.00775146484375 | 0 |
| 800, 900 | 0 | 0 |

These measurements leave small intermediate differences. They do not test
browser rasterization. Check the site in macOS Chrome before release,
especially punctuation, mixed-script text and cross-slice pairs.
