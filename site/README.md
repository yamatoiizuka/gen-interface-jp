# Site

This is the landing and font inspection site for Gen Interface JP. It covers
weight and family comparisons, reading samples, HarfBuzz shaping checks, and
the GitHub Release download entry point.

The demo loads published static and variable fonts from jsDelivr. In development
and production, Vite replaces `%APP_VERSION%` in `index.html` with the version
from `pyproject.toml`.

```html
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/gen-interface-jp@%APP_VERSION%/cdn/all.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/gen-interface-jp@%APP_VERSION%/cdn/variable.css">
```

Site development and builds work without local font outputs in `dist/`.
The tiny TTF files in `site/public/_font-subsets/` are static
assets used as build-time inputs for the Composition section's generated
SVG shape data. HarfBuzz/WASM is not loaded by the browser.

## Variable preview

Reading and Web Fonts each have their own Normal, Display and Variable
radio buttons. Like Type Tester, they stack on desktop and sit side by side
in the single-column layout. Both sections start in Normal at weight 400.
Normal and Display have eight weight stops (100–800). The other rows show
the fixed Optical Size (14 for Normal, 32 for Display) and Punctuation
Width (83). Choose Variable for integer steps across
wght 100–800, opsz 8–32 and PNWD 50–100. Switching modes preserves the
precise values until you adjust a slider.
Below opsz 14 only Japanese tracking expands. Open `/#variable` to start
Reading in Variable mode. Web Fonts updates its sample, CDN link and CSS
together. Variable mode uses the family name `Gen Interface JP Variable`.
Type Tester keeps its Normal/Display selector and continuous size slider.

## Development

Run these commands from the repository root.

```bash
npm ci --prefix site
make serve
```

After installation, you can also run `npm run dev` inside `site/`.

## Build

```bash
make site
```

`npm run build` regenerates `site/src/generated/compositionShapes.ts` from the
small checked-in TTF subsets before Vite bundles the site.

`make site` writes the Vite static build to `site/dist/`, which is also the
GitHub Pages artifact. The Pages workflow runs pytest, installs site dependencies,
lints the site and runs `make site` before deployment.
Pull requests run the same checks and skip deployment.

## Download URL

The download button uses the GitHub Release asset for the same version.

```text
https://github.com/yamatoiizuka/gen-interface-jp/releases/download/v<version>/GenInterfaceJP-<version>.zip
```

To override it, run the build with these variables in `site/`.

```bash
VITE_DOWNLOAD_URL="https://example.com/GenInterfaceJP.zip" \
VITE_DOWNLOAD_LABEL="Download" \
npm run build
```
