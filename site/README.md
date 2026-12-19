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
Reading opens with Variable checked. Drag inside the square to change
weight (100–800, rightward) and optical size (14–32, downward). Drag
the top or left rail to adjust one axis. Each rail accepts arrow keys,
Shift for larger steps, and Home and End. Unchecking selects the nearest
static weight and family (Normal at 14, Display at 32). Web Fonts uses
its own square to update both language samples and the CSS example. Vite serves the generated subsets at `./variable/` and
copies them into the site build when the generated stylesheet is present.
Restart Vite after generating the fonts. A checkout without these files
keeps the static site and its published CDN examples.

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
