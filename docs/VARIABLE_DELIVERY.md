# Gen Interface JP variable delivery

**Selected build — 2048-A-exact** (11.44 MB TTF, 5.16 MB WOFF2).
Normal and Display share 19,558 glyphs and 16 named instances. Default
weight is Thin (100). Set wght to 400 for Regular.

## Horizontal advances

The selected build preserves A's outline tolerances. It retains intermediate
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

## Reproduction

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
