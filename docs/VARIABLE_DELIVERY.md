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

Japanese outlines use two endpoints. Horizontal advances retain all eight
named weights. At each optical size, the upper and lower phantom points
interpolate between weights 100 and 800. This omits intermediate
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
  target. Compare old x as `x − xMin + lsb`. Among 265,504 nonempty Japanese glyph
  instances the counts at absolute differences 0, 1, 2 and 3 are 370,
  157,694, 99,527 and 7,913. The maximum error against unrounded Noto
  stays below one unit. At Regular it rises from 0.5 to 0.966475.
- Top bearings in `vmtx` follow the new outlines. Minimum top and bottom
  bearings in `vhea` change by at most one unit. The vertical origin
  differences at 0, 1, 2 and 3 units are 152,116, 107,172, 6,642 and 6
  respectively, including empty glyphs. All vertical advances match.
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
| two-axis | 13,510,220 | 5,690,836 |
| yaku | 13,679,516 | 5,694,756 |
| micro | 13,862,708 | 5,723,648 |
| micro/webfont (132 files) | | 8,979,476 |

The slices save 1,948,500 bytes (17.8%) over the Regular-default build.
They cost 719,716 bytes more than the old 8,259,760-byte delivery (+8.7%). CSS adds 103,295 bytes (30,675 gzip level 9). The total covers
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
| 200, 300, 500, 600 | 0.0078125 | 0 |
| 250 | 0.0078125 | 0.5 at opsz 8 or 14, 0 at 32 |
| 400 | 0.03125 | 0.017945 |
| 700 | 0.03125 | 0.020686 |
| 800, 900 | 0 | 0 |

These measurements leave small intermediate differences. They do not test
browser rasterization. Check the site in macOS Chrome before release,
especially punctuation, mixed-script text and cross-slice pairs.
