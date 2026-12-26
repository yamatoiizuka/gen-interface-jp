# Font Baking

This is the core pipeline for Gen Interface JP.

It builds the downloadable font families by merging Inter / Inter Display with
proportional Noto Sans JP, then applying the spacing and metric adjustments
defined for this project.

Source fonts are read from `vendor/fonts/`:

```text
vendor/fonts/
  Inter-4.1/
  Noto_Sans_JP/
```

Outputs:

```text
dist/ttf/
```

Use the Makefile entry point:

```bash
make font
```

Direct module execution:

```bash
PYTHONPATH=src python3 -m font.build
```

Generated outputs stay under `dist/` and are not committed.

## Static Noto outlines

Inter glyphs stay unchanged. The build recalculates every Noto glyph with
the same formula, including the five Latin ligatures U+FB00–U+FB04
(ﬀ ﬁ ﬂ ﬃ ﬄ) missing from Inter's cmap. Their outlines can move by 2–3 units
relative to 0.8.1.

Each weight uses the original Noto variable outlines at its tuned axis
position. The build combines UPM conversion, optical scaling, baseline and
family-specific spacing before rounding each coordinate once. The baked
instances supply layout and metrics. No separately built masters are required.

To check all 16 TTFs, retain `dist/intermediate/` from the same build and
pass the TTF directory built from main at dd28a38 (#44), with both family folders. The
verification script uses the development dependency `uharfbuzz`.

```bash
make font FONT_JOBS=6
PYTHONPATH=src .venv/bin/python scripts/verify_static_rounding.py /path/to/ttf-dd28a38
```

For a comparison with the pre-change PR #41 build using the same baker and ss09 fixes, add `--head` and pass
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
and contour endpoint against that main build. It also rejects visible shifts over
3 units horizontally or 1 vertically, and vertical origin shifts over 2.
The script reports timestamps, checksum and the automatic head flag for
LSB equal to xMin alongside the bounding box changes.
