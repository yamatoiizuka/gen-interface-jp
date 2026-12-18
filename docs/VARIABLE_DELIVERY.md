# Gen Interface JP variable delivery

**Selected profile — Strict.** The combined TTF is 10,527,316 bytes, up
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

## Build and inspect

Use the repository Python environment with the dev dependencies and vendor
fonts. Run from the repository root. The static comparison needs all 16
current TTFs in `dist/ttf/`.

```sh
PYTHONPATH=src python -m font.variable_direct
PYTHONPATH=src python -m font.variable_compact
PYTHONPATH=src python -m font.variable_delivery --compare
python -m http.server 8080 --bind 127.0.0.1
```

Open [the local comparison](http://127.0.0.1:8080/scripts/compare_variable.html).
Select a row for its specimen. Omit `--compare` to generate just
`dist/variable/delivery/GenInterfaceJP-VF.ttf` and its WOFF2 sibling.

## Size and precision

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

## Rendering measurements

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
