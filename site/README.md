# Site

This is the landing and font inspection site for Gen Interface JP. It covers
weight and family comparisons, reading samples, HarfBuzz shaping checks, and
the GitHub Release download entry point.

Static mode loads the npm package version from `pyproject.toml` through jsDelivr.
Vite replaces `%APP_VERSION%` in `index.html` at build time.

```html
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/gen-interface-jp@%APP_VERSION%/cdn/all.css">
```

Local `dist/ttf/` outputs are not required for site development or
builds. The tiny TTF files in `site/public/_font-subsets/` are static
assets used as build-time inputs for the Composition section's generated
SVG shape data. HarfBuzz/WASM is not loaded by the browser.

## Variable preview

Run `npm ci --prefix site` and `make site` at the repository root to build
the [Micro preview](../docs/ARCHITECTURE.md#micro-subsets). Vite serves the generated
`dist/variable/micro/webfont/` files under `./variable/` and copies the CSS
and its referenced WOFF2 files to `site/dist/variable/`. Running Vite directly
without these assets leaves the static CDN examples available.

Reading and Web Fonts each have their own Normal, Display and Variable
radio buttons. Both start in Normal at weight 400. The static opsz slider
also selects Normal (14) or Display (32). Both use eight weights (100–800)
and keep PNWD fixed at 83. Choose Variable for integer steps across
wght 100–800, opsz 8–32 and PNWD 50–100. Switching modes preserves the
precise values until you adjust a slider.
Below opsz 14 only Japanese tracking expands. Open `/#variable` to start
Reading in Variable mode. Web Fonts updates its sample and CSS together.
Type Tester keeps its Normal/Display selector and continuous size slider.

Without the variable assets, only Normal and Display are available.
PNWD requires a font with that axis. Reload Vite after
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

Without generated Micro assets, this starts a static-only preview.

## Build

```bash
make site
```

`npm run build` regenerates `site/src/generated/compositionShapes.ts` from the
small checked-in TTF subsets before Vite bundles the site.

`make site` writes the Vite static build to `site/dist/`, which is also the
GitHub Pages artifact. The Pages workflow installs dependencies, lints the site,
runs `make preview` (static TTFs plus `make site`) and runs pytest before deployment.
Pull requests run the same checks and skip deployment.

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
