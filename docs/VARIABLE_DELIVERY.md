# Gen Interface JP variable delivery

## Current draft — inter-2048/micro

The delivery candidate combines Normal and Display in one 2048 UPM font
(12.89 MB TTF, 6.02 MB WOFF2). The axes are wght 100–800, opsz 8–32 and
YAKU 50–100. The defaults are 400, 14 and 83. Below opsz 14, only
Japanese tracking changes. YAKU adjusts 42 punctuation characters. Values
outside the fvar range clamp Japanese and Latin weights together.

Run from the repository root with the development dependencies and vendor
fonts. Keep the direct masters for glyph mapping.

```sh
export PYTHONPATH=src
python -m font.variable_direct
python -m font.variable_compact --raw-only
python -m font.variable_delivery
python -m font.variable_inter
python -m font.variable_yaku
python -m font.variable_micro
python -m webfont.variable --micro --jobs 6
python -m pytest -q
```

The last two build commands write `GenInterfaceJP-VF.{ttf,woff2}` and
`webfont/vf.css` plus numbered WOFF2 files under
`dist/variable/delivery/inter-2048/micro/`. Install the CSS and its sibling fonts
together. Preserve rule order and let the browser choose subsets on demand.

```css
body {
  font-family: "Gen Interface JP VF", sans-serif;
  font-weight: 400;
  font-optical-sizing: none;
  font-variation-settings: "opsz" 14, "YAKU" 83;
}
h1 {
  font-weight: 700;
  font-variation-settings: "opsz" 32;
}
```

### Why the profile changed

The reference for Latin is now Inter Variable 4.1. The Thin and ExtraBold
targets are 125 and 775, with linear transitions to 200 and 700. We observed
lighter rendering with avar 2 in macOS Chrome. The avar 1 build keeps post
format 2 and reuses Inter's own tuples and positioning, limited to
125–775. A temporary Inter axis isolates the Japanese rebase and disappears
before serialization of the final font. The 4.10 MB prototype required CSS to synchronize axes.

The Japanese input uses 4-unit base and 6-unit delta grids for eligible
glyphs. The compiler repairs inferred points at the heavy endpoint and
stores separate deltas below and above Regular. This costs more space and
approximates Japanese interpolation. The further 4.46 MB experiment
introduced additional rounding and was set aside.

`font.variable_inter.weight_map` derives the avar 1 mapping from Inter's
normalized coordinates at every integer weight and keeps 45 knots. The
mapping stays within 2/16384 of the sampled values. Recheck the glyph order
and GPOS lookup positions when changing the source versions. The tests
check all 701 integer coordinates when the output is present.

### Weight endpoints

Gen 100 and 800 are the normalized endpoints −1 and 1 for both scripts.
Inter's weight deltas in gvar, HVAR and GDEF are scaled to 125 and 775 and
rounded. An earlier build kept Inter's full 100–900 span and placed the
Japanese peaks inside it, with fvar bounds of 99.375 and 801. At those
bounds the Japanese glyphs returned to Regular while Latin kept moving.
Limiting Inter removed the margins, 281,616 bytes from the two-axis TTF,
19,020 bytes from its WOFF2 and 632,152 bytes from the 132 subsets, mostly
the per-file avar table.

Latin now differs from the statically instantiated Inter masters by at most
one unit per coordinate and advance. At Display ExtraBold 774 Inter glyphs
have a one-unit outline difference and 619 advances differ by one unit. At
Normal Thin and Regular there are none. CoreText and HarfBuzz return the
same outlines and advances for 東, あ and a at 100, 250, 400, 600 and 800,
and both clamp 50 and 900 to the endpoints.

### Selective Regular masters

Japanese glyphs interpolate between Thin and ExtraBold, so Regular is a
computed outline. Against the static Regular master it was off by a median
of 4 units and at most 8 across the single-span glyphs. `regular_masters`
measures that difference for every such glyph at build time. Where it
reaches `REGULAR_LIMIT` (6 units), the Regular master becomes the default
outline, rounded to the 4-unit base grid, and both weight tuples are
rebuilt against it with a 2-unit IUP tolerance. Thin and ExtraBold keep
the outlines the two-master interpolation gave them.

The selection is recomputed on every build. In this build it covers 1,134
glyphs, which end within 2 units of the master. The largest remaining
Regular difference is 5 units. The cost is 180,980 bytes in the two-axis
TTF, 117,276 bytes in its WOFF2 and 134,032 bytes across the 132 subsets.
Other weights barely move. Bold still peaks near 11 units and Display
ExtraBold at 10. The rebuilt tuples add up to 2 units at Thin for the
selected glyphs, raising its maximum from 3 to about 5.

Storing Regular for every single-span glyph was measured at about +0.3 MB
of WOFF2 on the 4-unit grid and +1.1 MB for exact outlines. Lowering the
limit to 5 selects 6,675 glyphs and costs about as much as storing all of
them, because the differences cluster at 4 and 5 units.

### Japanese weight endpoints in macOS Chrome (earlier build)

Implicit gvar bounds made Japanese Thin too heavy and ExtraBold too light
in macOS Chrome while the peaks for 100 and 800 lay inside the axis. That
build set the outer edges to −1 and 1. The peaks are now the endpoints
themselves. The table below was measured before that change and has not
been repeated in Chrome.

At 48 px and device scale 2, the summed pixel darkness of `東京 晴れ 書体かな`
relative to the matching static Normal font changed as follows (opsz 14).

| Weight | Before | After |
| --- | ---: | ---: |
| 100 | +13.59% | +0.08% |
| 200 | +6.58% | −0.09% |
| 300 | +1.11% | −1.19% |
| 400 | +0.18% | +0.18% |
| 500 | −4.88% | −1.22% |
| 600 | −7.25% | −0.90% |
| 700 | −8.77% | −0.34% |
| 800 | −9.81% | +0.15% |

For the kanji and kana extracted from the Reading section, the Thin
difference at 12, 21 and 32 px fell from +14.8–14.9% to −0.08–0.09%
at opsz 14 and device scale 2. The `Tokyo Clear 27` sample had zero
changed pixels between the two variable builds at all eight weights and
both optical endpoints. These measurements apply to those samples only.

### Google Fonts slicing

The first 124 unicode ranges follow the [Noto Sans JP v57 CSS snapshot](https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@100..900&display=swap).
The build uses the vendored Japanese plan followed by pinned Cyrillic,
Vietnamese, Latin Extended and Latin rules. The overlaps are intentional.
Eight more slices cover the remaining 1,526 Gen codepoints. No live CSS
fetch is needed. X and o stabilize CoreText rasterization. U+0301 retains
a GDEF mark class for two slices with combining marks. These internal
glyphs do not extend the CSS ranges. Vertical metrics, BASE and applicable
vertical substitutions and positioning are retained.

| WOFF2 transferred on the site benchmark before the endpoint fixes | Files | Bytes |
| --- | ---: | ---: |
| Earlier ASCII regrouping | 24 | 1,054,220 |
| Project-specific horizontal slices | 9 | 602,736 |
| Google ranges with overlap removed from slice 118 | 25 | 1,085,820 |
| **Selected Google ranges in original order** | **25** | **1,198,580** |

The 603 KB strategy changed the grouping and dropped vertical data. The
selected strategy prioritizes matching the upstream ranges. All 132 files
total about 8.68 MB. CSS adds about 31 KB gzipped. Byte counts are local
measurements and vary slightly with timestamps and compression versions.

### YAKU stage

The three-axis build adds 7,708 bytes to the TTF, 2,464 bytes to
the single WOFF2 (5,987,260 bytes), and 12,048 bytes across all 132
subsets. It reuses the two-axis slice plan. YAKU runs from 50 to 100.
The default of 83 corresponds to the existing 34% reduction of the
half-em spacing difference before tracking. Actual default advances
preserve Gen's optical tracking and can vary by character.

In macOS Chrome at 128 px, all 48 tested advances at 83 matched the
two-axis web fonts for eight weights at opsz 14 and 32. The 42 adjustable
characters measured 64 px at 50 and 128 px at 100. The six excluded
symbols (〒＃＄＆＊￥) retained Gen spacing at both ends.

The GPOS `halt` values carry variation deltas that cancel each YAKU move.
With halt applied, the 42 characters keep the advance and ink position of
the default at every YAKU value, within one and two units. Without those
deltas the fixed −625 adjustment left a 399-unit advance at YAKU 50 and
1,423 at 100. `vhal` and vertical advances do not depend on YAKU.

### Micro stage

Extending opsz to 8 with Japanese tracking adds 183,068 bytes to the
YAKU TTF and 36,932 bytes to its WOFF2 (6,024,192 bytes). The 132
subsets total 8,259,760 bytes. At opsz 14, 23 and 32, all 19,558
horizontal advances matched the previous YAKU build at all eight weights.
At opsz 8, all advances matched the former opsz 10 endpoint across all
eight weights at YAKU 50, 83 and 100.

In macOS Chrome, the split font rendered the same Latin sample across
eight weights with identical screenshots at every integer opsz from 8 to 14. At a CSS
font size of 128 px, moving from 14 to 8 added 1.6875 px to 日 and 2.5 px
to か, 。 and ・ at weight 400 and YAKU 83.

### Kerning across subset boundaries

The static 0.8.1 CSS puts period and comma in slice 118 and U+0020
in 119. The variable CSS resolves all three to slice 123. Chrome can
apply the Inter pair adjustment only when the two characters share a
font run. At Display ExtraBold and VF 800/32, HarfBuzz on both full
TTFs and Inter Variable 775/32 gives −82 units per punctuation-space
pair (2048 UPM). In the split web fonts only the VF retains it.

To isolate this effect, measure each printable ASCII pair as a separate
inline block with preserved whitespace at 128 px in macOS Chrome.
Subtract its width with `font-kerning: none` from the default width for
each family. Compare the two adjustments at weights 100–800 by 100
and opsz 14 and 32. Among pairs whose grouping changes, 245 distinct
ASCII pairs differed by at least 8/2048 em in one or more settings.
Period-space and comma-space reached the threshold at 500–800.
Turning off kerning globally would also suppress valid Inter positioning.

The reverse can occur outside ASCII. At 800/32, the full static,
variable and corresponding Inter fonts all kern `Tă` by −216 units.
Only the split static font preserves that pair. The split VF preserves
the adjustment for ellipsis followed by a space, like period and comma.

### Validation scope

- macOS Chrome matched the Inter ASCII and English reference samples at
  32 weights, opsz 14 and 32, and 12, 14, 16, 20, 24, 32, 40 and 48 px.
  Six mixed, Japanese and English samples matched the full VF at 18 px.
- HarfBuzz matched full-font outlines and horizontal advances on 18,916
  codepoints at all 16 named locations. The subsets retain 13,416 variation
  selector mappings. A vertical shaping check covered 472 kana, punctuation
  and width variants at three weights and both optical sizes.
- These checks do not establish full vertical support, cross-slice shaping
  for every string or rendering parity on other platforms. The original
  removal of extreme vertical forms remains in effect. Static releases
  still use their independent build. The baker results below apply only
  to the earlier profiles.

## Earlier static export study

**Earlier input profile — 2048-A-exact** (11.44 MB TTF, 5.16 MB WOFF2).
Normal and Display share 19,558 glyphs and 16 named instances. Default
weight is Thin (100). Set wght to 400 for Regular.

## Horizontal advances

The input profile preserves A's outline tolerances. It retains intermediate
weight peaks when dropping them would change the distance between horizontal
phantom points, including weight × optical size terms. This changed gvar
data for 417 glyphs. HarfBuzz reads HVAR in the live VF. Full instancing
with ofl-font-baker 0.4.11 and fontTools 4.67.0 derives advances from gvar.

| Measurement | Original 2048 A | 2048-A-exact |
| --- | ---: | ---: |
| TTF bytes | 11,244,132 | 11,436,332 (+1.71%) |
| WOFF2 bytes | 5,060,260 | 5,158,540 (+1.94%) |
| Release vs live VF | 34 | 34 |
| Release vs export | 2,462 | 34 |
| Live VF vs export | 2,435 | 0 |
| Maximum release vs export difference (units) | 5 | 1 |

All 312,928 glyph-instance pairs were checked at scale 2048. The remaining
one-unit differences from the release are in Normal Medium (17), Normal
Bold (11), Display Medium (2) and Display Bold (4). The export command
fails on any live VF vs export mismatch for the selected profile.
The image and raster scores below cover the original comparison builds.
The new measurement covers file size and horizontal advances only.

![Normal Regular with the static reference, three variable builds and two static exports](images/variable-upm-regular.png)

## Reproducing the earlier profiles

Use the repository Python environment with dev dependencies and vendor fonts.
Run from the repository root. For the comparisons, populate `dist/ttf/`
with the 16 current static TTFs before running the export step.

```sh
export PYTHONPATH=src
python -m font.variable_direct
python -m font.variable_compact --raw-only
python -m font.variable_delivery
python -m font.variable_export --delivery
```

The delivery step reads `dist/variable/compact/all-peaks.ttf`, reduces
16,337 glyphs in memory and skips the intermediate 14.07 MB TTF.
The selected files are `dist/variable/delivery/2048-A-exact/GenInterfaceJP-VF.ttf`
and its WOFF2 sibling. The optional export step runs the instancing and
metadata functions from ofl-font-baker, writes 16 TTFs in the profile's
`static/` directory, checks coverage and records HarfBuzz advance differences
in `advances.json`. It leaves the independent static release build intact.

To compare all profiles, replace the last two commands above with the following.

```sh
python -m font.variable_delivery --compare
python -m font.variable_export --delivery
python -m font.variable_export --delivery 2048-A
python -m font.variable_export --delivery 2048-B
python -m font.variable_export --delivery 1000
python -m http.server 8080 --bind 127.0.0.1
```

Open the [UPM comparison](http://127.0.0.1:8080/scripts/compare_upm.html)
or [1000 UPM Latin study](http://127.0.0.1:8080/scripts/compare_variable.html).
Comparison builds are kept in sibling directories `2048-A/`, `2048-B/` and `1000/`.
Measurements used the existing all-peaks input. Timestamps and name records
can change compressed sizes slightly.

## Earlier UPM comparison

All three use Strict Latin precision. The tolerances below apply to other
simple glyphs. A scales the previous budgets by 2048/1000 to preserve
their size relative to the em. B uses the original numerical budgets on
the finer grid. Only the 1000 UPM control rescales coordinates.

| Build | Peak tolerance | IUP tolerance | TTF (MB) | WOFF2 (MB) |
| --- | ---: | ---: | ---: | ---: |
| 1000 Strict | 1.75 | 2.5 | 10.53 | 4.41 |
| **2048 A** | **3.584** | **5.12** | **11.24** | **5.06** |
| 2048 B | 1.75 | 2.5 | 11.78 | 5.60 |

Chrome 159 on macOS rendered each character at 48 px with fixed origins.
Scores divide the sum of absolute pixel alpha differences by the reference
ink in the current 0.8.1 static TTF. Each instance has equal weight.
These are raster measurements, not perceptual quality scores.

| Render vs current TTF | Han (12,747) | Kana (176) | ASCII (94) | Different advances | Max advance difference |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1000 VF | 1.058% | 0.852% | 1.052% | 160,205 | 4 |
| **2048 A VF** | **0.569%** | **0.515%** | **0.339%** | **34** | **1** |
| 2048 B VF | 0.523% | 0.479% | 0.339% | 34 | 1 |
| 1000 export | 1.165% | 0.945% | 1.053% | 160,843 | 6 |
| **2048 A export** | **0.554%** | **0.523%** | **0.338%** | **2,462** | **5** |
| 2048 B export | 0.508% | 0.488% | 0.338% | 1,654 | 3 |

Advance comparisons cover 312,928 glyph-instance pairs at HarfBuzz scale
2048. Both A and B match all tested Han and kana advances in both formats.
A's static exports differ from A's live VF in 2,435 advances (maximum 5).
The original A VF has only three ASCII advance differences across the
16 instances. The straight double quote in Normal Medium and both the
straight double quote and digit 2 in Normal Bold are one unit narrower.
Keep the existing static pipeline when exact reproduction matters.

In the 16 px mixed Japanese and Latin sample shown above, the maximum
line-width difference across instances fell from 0.155 px at 1000 UPM
to 0.008 px for A. This is a measurement of that line, not a bound on
arbitrary text.

### 2048 A by instance

Both groups of columns use the current static TTF as the reference.

| Instance | VF Han | VF kana | VF ASCII | Export Han | Export kana | Export ASCII |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal 100 | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% |
| Normal 200 | 1.194% | 1.096% | 0.618% | 1.151% | 1.108% | 0.618% |
| Normal 300 | 0.849% | 0.778% | 0.529% | 0.816% | 0.784% | 0.529% |
| Normal 400 | 0.695% | 0.624% | 0.318% | 0.706% | 0.658% | 0.315% |
| Normal 500 | 0.636% | 0.573% | 0.345% | 0.612% | 0.580% | 0.345% |
| Normal 600 | 0.591% | 0.528% | 0.365% | 0.571% | 0.534% | 0.365% |
| Normal 700 | 0.559% | 0.475% | 0.353% | 0.545% | 0.472% | 0.353% |
| Normal 800 | 0.136% | 0.111% | 0.000% | 0.137% | 0.110% | 0.000% |
| Display 100 | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% |
| Display 200 | 1.018% | 0.976% | 0.673% | 0.968% | 0.989% | 0.673% |
| Display 300 | 0.813% | 0.645% | 0.625% | 0.781% | 0.652% | 0.625% |
| Display 400 | 0.651% | 0.566% | 0.435% | 0.663% | 0.599% | 0.431% |
| Display 500 | 0.620% | 0.546% | 0.401% | 0.596% | 0.554% | 0.401% |
| Display 600 | 0.574% | 0.505% | 0.383% | 0.553% | 0.512% | 0.383% |
| Display 700 | 0.530% | 0.522% | 0.372% | 0.516% | 0.521% | 0.372% |
| Display 800 | 0.243% | 0.287% | 0.000% | 0.244% | 0.287% | 0.000% |

## Earlier 1000 UPM Latin comparison

**1000 UPM control — Strict.** The combined TTF is 10,527,316 bytes, up
386,044 bytes from the 10,141,272-byte baseline. WOFF2 grew by about
170 KB. At 48 px the mean difference against the existing static fonts
fell by 22.9% for isolated ASCII characters. Display benefited most.
At 16 px the difference for a typeset line fell by 6.7%.

![Display Light compared with the static TTF](images/variable-display-light.png)

The specimen shows the original static TTF, baseline, Light, Medium and
Strict in that order. Below, blue marks darker static pixels and orange
marks darker variable pixels. The overlays amplify the difference threefold.
Each character starts at the same origin in both renders.

Measurements used the existing 2048 UPM compact intermediate. Rebuilding
from the vendor fonts may change name records, timestamps and file sizes.

### Latin precision budgets

| Profile | Peak tolerance | IUP tolerance | TTF (MB) | WOFF2 (MB) |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 1.75 | 2.5 | 10.14 | 4.24 |
| Light | 1.25 | 1.5 | 10.22 | 4.29 |
| Medium | 0.75 | 1 | 10.44 | 4.39 |
| Strict | Keep all | 0 | 10.53 | 4.41 |

Tolerances apply to the Latin selection in 1000 UPM design units.
The baseline also omits one-unit horizontal cross terms on the 2048 UPM
input grid. Non-Latin settings stay at baseline. The selection covers
1,722 glyphs including related alternates and components. Of these, 553
had different decoded gvar data in Strict. No other glyph deltas changed.
HarfBuzz horizontal advances matched the baseline for all 19,558 glyphs
at all 16 named instances.

Strict preserves the Latin peaks available in the compact input. Conversion
to 1000 UPM still rounds coordinates. The vendor VF and static Inter
sources also have different outlines. Keep the independent static build
for release fidelity. Default weight is Thin (100). Set wght explicitly
for Regular (400).

### Rendering measurements

Chrome 159 on macOS rendered each TTF on Canvas against the corresponding
0.8.1 static TTF. Each score divides the sum of absolute pixel alpha
differences by the sum of static alpha values. Lower is closer. Averages
give each instance equal weight. These scores measure raster differences. They do not quantify perceived
quality. Results may vary across platforms and browsers.

### Isolated ASCII at 48 px

The 94 characters from U+0021 through U+007E use fixed origins.

| Instance | Baseline | Light | Medium | Strict |
| --- | ---: | ---: | ---: | ---: |
| Normal 100 | 1.076% | 1.076% | 1.076% | 1.076% |
| Normal 200 | 1.531% | 1.664% | 1.594% | 1.535% |
| Normal 300 | 1.722% | 1.425% | 1.220% | 1.197% |
| Normal 400 | 0.950% | 0.898% | 0.893% | 0.891% |
| Normal 500 | 0.955% | 0.825% | 0.803% | 0.796% |
| Normal 600 | 0.955% | 0.839% | 0.773% | 0.765% |
| Normal 700 | 0.766% | 0.720% | 0.696% | 0.704% |
| Normal 800 | 0.432% | 0.386% | 0.383% | 0.382% |
| Normal mean | 1.048% | 0.979% | 0.930% | 0.918% |
| Display 100 | 2.294% | 1.889% | 1.661% | 1.467% |
| Display 200 | 2.197% | 2.085% | 2.239% | 1.890% |
| Display 300 | 2.288% | 1.971% | 1.706% | 1.550% |
| Display 400 | 1.666% | 1.419% | 1.307% | 1.241% |
| Display 500 | 1.524% | 1.201% | 1.091% | 1.013% |
| Display 600 | 1.449% | 1.180% | 1.032% | 0.937% |
| Display 700 | 1.194% | 1.000% | 0.927% | 0.868% |
| Display 800 | 0.842% | 0.658% | 0.596% | 0.527% |
| Display mean | 1.682% | 1.425% | 1.320% | 1.187% |
| Overall mean | 1.365% | 1.202% | 1.125% | 1.052% |

Normal Thin uses the default outline and shows no improvement. Normal
ExtraLight is slightly farther from the reference under Strict. The
profile choice optimizes the overall result, especially Display.

### Mean across all 16 instances

The text sample is `Gen Interface JP  Tokyo  012345` with natural spacing
on a 2× canvas. Its differences include accumulated positioning changes.
Compare profiles within a row.

| Sample | Baseline | Light | Medium | Strict |
| --- | ---: | ---: | ---: | ---: |
| Letters (52) | 1.256% | 1.138% | 1.057% | 0.985% |
| Digits (10) | 1.588% | 1.330% | 1.229% | 1.172% |
| Accented Latin and ß | 1.399% | 1.285% | 1.220% | 1.120% |
| Text 16 px | 4.469% | 4.301% | 4.215% | 4.169% |
| Text 24 px | 4.085% | 3.982% | 3.894% | 3.865% |
| Text 48 px | 3.990% | 3.876% | 3.789% | 3.766% |
