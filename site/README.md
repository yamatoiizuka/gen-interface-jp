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

Open `/#variable` to enable Variable in Reading. The font axes are weight
100–800, optical size 8–32 and punctuation width 50–100. The font defaults
are 100, 14 and 83. Reading explicitly requests weight 400, opsz 14 and
YAKU 83 through CSS. Below opsz 14 only Japanese tracking expands. Web Fonts
has separate controls for its sample and CSS example. Type Tester uses
Normal and Display rows. Reload Vite after regenerating the fonts.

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
