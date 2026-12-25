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

Run `npm ci --prefix site` and `make site` at the repository root to build
the [Micro preview](../docs/VARIABLE_DELIVERY.md). Vite serves the generated
`dist/variable/micro/webfont/` files under `./variable/` and copies the CSS
and its referenced WOFF2 files to `site/dist/variable/`. Running Vite directly
without these assets leaves the static CDN examples available.

Reading and Web Fonts each start at wght 400, opsz 14 and YAKU 83.
In static mode, use the arrow keys or drag to choose one of eight weights
(100–800) and switch between Normal (14) and Display (32). YAKU stays at
Gen (83). Check Variable for integer steps across wght 100–800, opsz 8–32
and YAKU 50–100. Switching back to static preserves the precise values.
Below opsz 14 only Japanese tracking expands. Open `/#variable` to start
Reading in Variable mode. Web Fonts updates its sample and CSS together.
Type Tester keeps its Normal/Display selector and continuous size slider.

Without the variable assets, only the static weight and optical size
controls appear. YAKU requires a font with that axis. Reload Vite after
regenerating the fonts.

## Development

Run from the repository root:

```bash
make serve
```

This generates Micro subsets before starting Vite.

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
GitHub Pages artifact uploaded by `.github/workflows/pages.yml`. It includes the local Micro preview.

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
