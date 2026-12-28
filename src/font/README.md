# Gen Interface JP font build

Run commands at the repository root with the development dependencies
(`uv sync --frozen --extra dev`) and the bundled fonts in `vendor/fonts/`.
Install site dependencies with `npm ci --prefix site` before building the site.

| Target | Outputs |
| --- | --- |
| `make masters` | Compatible Inter/Noto grid and adjusted Japanese master |
| `make font` | Sixteen static TTFs in `dist/ttf/` |
| `make variable` | Two-axis, PNWD and Micro TTFs and WOFF2s in `dist/variable/` |
| `make variable-webfont` | Micro CSS and 132 slices in `dist/variable/micro/webfont/` |
| `make preview` | Static TTFs and `site/dist/` |
| `make webfont` | Static webfont package input in `dist/webfont/gen-interface-jp/` |

Run `PYTHONPATH=src .venv/bin/python -m font.build normal Regular` to build
one static face without a variable build. Static fonts use official Inter
faces except at the two tuned edges. The separate variable grid samples
InterVariable at eight weights and two optical sizes. Both use
`build_family` and `_write_noto_geometry`. The variable font interpolates
rounded Japanese endpoints at 2048 UPM. Normal agrees with static at both
endpoints. Display uses an integer translation and can differ by one unit
there. Against unrounded Noto, static outlines differ by at most 0.5
units and interpolated shapes by 0.9826. At intermediate weights the
two builds differ by at most one unit per coordinate. Thin is the default and STAT marks Regular as standard.

See [architecture](../../docs/ARCHITECTURE.md) and
[variable delivery](../../docs/ARCHITECTURE.md#build-and-use).
`variation_tables.py` shares OpenType lookup, variation store and phantom point helpers across stages.

Run `PYTHONPATH=src python3 -m font.build` for both families. Generated files under `dist/` are untracked.

## Static Noto outlines

Inter outlines stay unchanged. The build recalculates every Noto glyph with
the same formula, including the five Latin ligatures U+FB00–U+FB04
(ﬀ ﬁ ﬂ ﬃ ﬄ) missing from Inter's cmap. Their outlines can move by 2–3 units
relative to 0.8.1.

Each weight uses the original Noto variable outlines at its tuned axis
position. The build combines UPM conversion, optical scaling, baseline and
family-specific spacing before rounding each coordinate once. The baked
instances supply layout and metrics. No separately built masters are required.

To check all 16 TTFs, retain `dist/intermediate/` from the same build and
pass the main dd28a38 (#44) TTF directory containing both family folders. Use the same
baker and development dependencies for both builds so layout tables and
Inter metrics match. The variable font build and this verification script both use `uharfbuzz`.

```bash
make font FONT_JOBS=6
PYTHONPATH=src .venv/bin/python scripts/verify_static_rounding.py /path/to/ttf-pr44
```

For a comparison with a pre-change PR #41 build using the same merge fixes, add `--head` and pass
its saved TTF directory. This also checks byte equality of Inter
glyphs and unchanged tables, including vmtx. `oldMaxXY` and `maxXY` measure
point errors against the same fractional reference. `shiftDelta` isolates
the largest placement difference from using integer intermediate LSBs.

`visible` counts nonempty glyphs by maximum absolute coordinate change
after applying the old LSB. `origins` counts absolute vertical origin changes
including empty slots. `HB-dy` counts signed changes in vertical y_offset.
The script reads baseline `palt` directly from Noto’s GPOS table and compares
it with the build reader. It counts the five ligatures under `noto` and
reports them separately as `noto_ligatures_U+FB00-FB04`.
It checks every Noto point flag (including `OVERLAP_SIMPLE`)
and contour endpoint against the reference build. It also rejects visible shifts over
3 units horizontally or 1 vertically, and vertical origin shifts over 2.
The script reports timestamps, checksum and the automatic head flag for
LSB equal to xMin alongside the bounding box changes.
