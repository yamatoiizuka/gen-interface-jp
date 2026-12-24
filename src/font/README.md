# Gen Interface JP font build

Run commands at the repository root with the development dependencies
(`uv sync --frozen --extra dev`) and the bundled fonts in `vendor/fonts/`.
Install site dependencies with `npm ci --prefix site` before building the site.

| Target | Outputs |
| --- | --- |
| `make masters` | Compatible Inter/Noto grid and adjusted Japanese master |
| `make font` | Sixteen static TTFs in `dist/ttf/` |
| `make variable` | Two-axis, YAKU and Micro TTFs and WOFF2s in `dist/variable/` |
| `make variable-webfont` | Micro CSS and 132 slices in `dist/variable/micro/webfont/` |
| `make preview` | Static TTFs, variable fonts, subsets and `site/dist/` |
| `make webfont` | Static webfont package input in `dist/webfont/gen-interface-jp/` |

The targets build their prerequisites. For incremental work after `make masters`,
run `PYTHONPATH=src .venv/bin/python -m font.build normal Regular` to regenerate
one static face. Keep `dist/variable/direct/` (including `work/` and `masters/`)
and `dist/variable/master/` together. Rebuild both after vendor or spacing changes.

`variable_direct` uses vendor variable inputs at eight weights and two optical
sizes. `noto_master` evaluates the original Noto outlines with the spacing
decisions from that grid. Static exports use official Inter faces except at
the two adjusted edges. Variable builds reuse the complete direct Inter grid
on the Japanese weight curve. Thin (100) is the default at 2048 UPM.
Japanese outlines and vertical origins interpolate between Thin and Black.
Static export uses the same endpoints. STAT marks Regular (400) as standard.
The site consumes Micro.

See [architecture](../../docs/ARCHITECTURE.md) and
[variable delivery](../../docs/VARIABLE_DELIVERY.md) for checks and limitations.
