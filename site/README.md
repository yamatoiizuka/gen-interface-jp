# Site

This is the landing and font inspection site for Gen Interface JP. It covers
weight and family comparisons, reading samples, HarfBuzz shaping checks, and
the GitHub Release download entry point.

The site loads the published web font CSS from npm through jsDelivr:

```html
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/gen-interface-jp@latest/cdn/all.css">
```

Local `dist/ttf/` outputs are not required for site development or
builds. The tiny TTF files in `site/public/_font-subsets/` are static
assets used as build-time inputs for the Composition section's generated
SVG shape data. HarfBuzz/WASM is not loaded by the browser.

## Variable preview

Follow the [variable delivery build](../docs/VARIABLE_DELIVERY.md) through
`webfont.variable` before starting Vite. Open `/#variable` on the dev server.
Reading opens with Variable checked. Its sliders adjust weight (100–800) and
optical size (14–32) in single units. Unchecking selects the nearest static
weight and family (Normal at 14, Display at 32). Web Fonts applies its
own settings to both language samples and the CSS example. Vite serves the generated subsets at `./variable/` and
copies them into the site build when the generated stylesheet is present.
Restart Vite after generating the fonts. A checkout without these files
keeps the static site and its published CDN examples.

Reading, Web Fonts and Type Tester use `document.fonts.load` with the
sample text, including the current edits in each tester row. Hovering or
focusing a family control starts loading its subsets. Selection waits for
the requested files before swapping the preview. Late results from older
selections are ignored. Both variable axes reuse the same files.

### Optional punctuation width

After building the two-axis VF, run these commands at the repository root.

```bash
PYTHONPATH=src python -m font.variable_yaku
PYTHONPATH=src python -m webfont.variable --yaku --jobs 6
```

Restart Vite. When `inter-2048/yaku/webfont/vf.css` is present, Reading and
Web Fonts expose a third slider in Variable mode. The Gen label marks the
default of 83. Use 50 for half width and 100 for full width. The six
fullwidth symbols 〒＃＄＆＊￥ are unaffected.
Leave ss09 off to control these glyphs with the slider.

### Micro preview

After building the YAKU font, run the following from the repository root.

```bash
PYTHONPATH=src python -m font.variable_micro
PYTHONPATH=src python -m webfont.variable --micro --jobs 6
```

Restart Vite to use this profile in preference to the YAKU and two-axis
builds. The Variable sliders in Reading and Web Fonts now reach opsz 10.
Below 14, Japanese tracking expands while Latin remains at Normal.
Reading starts at 14. Switching to static in this range selects Normal.

## Development

Run from the repository root:

```bash
make serve
```

This only starts the Vite development server. Font display depends on the
published npm CSS.

To run directly inside `site/`:

```bash
npm run dev
```

Local `dist/` outputs are not required.

## Build

```bash
make site
```

`npm run build` regenerates `site/src/generated/compositionShapes.ts` from the
small checked-in TTF subsets before Vite bundles the site.

`make site` writes the Vite static build to `site/dist/`, which is also the
GitHub Pages artifact uploaded by `.github/workflows/pages.yml`. It does not
bundle font files for site display.

## Download URL

The download button defaults to the latest GitHub Release asset:

```text
https://github.com/yamatoiizuka/gen-interface-jp/releases/latest/download/GenInterfaceJP.zip
```

Override it at build time:

```bash
VITE_DOWNLOAD_URL="https://example.com/GenInterfaceJP.zip" \
VITE_DOWNLOAD_LABEL="Download" \
npm run build
```
