# Release Packaging

This pipeline packages generated outputs for distribution.

It creates a GitHub Release zip of the TTFs (for users installing the
font into design tools, OS font folders, or bitmap conversion utilities)
and prepares npm and Pages-hosted web font directories that deliver the
font on the web via CSS + unicode-range subset WOFF2.

## Build

```bash
make release
```

This target runs `make webfont` and `make variable-webfont` to build the
static and variable TTFs and their web subsets. With those files in place,
you can repeat just the packaging step.

```bash
PYTHONPATH=src python3 -m release.build
```

## npm Publishing

The publishable npm package is `dist/release/npm/`. During `make release`,
the `[project].version` from `pyproject.toml` is written into
`dist/release/npm/package.json`.

The package also includes the HTTP client, TypeScript declarations and CLI from
`worker/src/`. Only the API host needs the source TTFs and HarfBuzz. To test a
local build in another project before publishing, use `npm pack ./dist/release/npm`
and install the resulting tarball with `npm install /path/to/file.tgz`. See the
[API guide](../../worker/README.md) for the server and command-line examples.

Before publishing:

```bash
make npm-pack
make npm-publish-dry-run
```

Publish:

```bash
make npm-publish
```

Override npm publish flags with `NPM_PUBLISH_FLAGS`:

```bash
make npm-publish NPM_PUBLISH_FLAGS="--access public --tag next"
```

The npm cache defaults to the repository-local `.npm-cache/` directory. Override
it with `NPM_CACHE` if needed:

```bash
make npm-pack NPM_CACHE=/tmp/gen-interface-jp-npm-cache
```

## Offline character checks

The release build reads the Unicode cmap from all 17 full TTFs and fails if
they disagree. The npm package and `GenInterfaceJP-<version>-check.zip`
share the same checker and `coverage.json`. The standalone ZIP runs on Node.js 22.17+
without npm, network access or a running subset service. By default the
checker uses the full release. It shares two presets with the subset server.
`jis1` includes kana, Latin, digits, symbols and JIS level 1 kanji.
`jis2` adds level 2 kanji to `jis1`.

After extracting the archive, store its folder as `tools/gen-interface-jp`
in the consuming project. Use the same release as the fonts you ship.

```sh
node tools/gen-interface-jp/check.mjs locales/*.json labels.txt
node tools/gen-interface-jp/check.mjs --preset jis1 "locales/*.json"
node tools/gen-interface-jp/check.mjs --font device.ttf "locales/*.json"
```

Use `--font` to check the shipped TTF directly (Unicode cmap format 4 or 12).
If CI cannot access that file, you can still build and copy a standalone
checker with a table specific to the device. Rebuild it when the TTF changes.

```sh
PYTHONPATH=src .venv/bin/python -m release.coverage device.ttf
node dist/check/check.mjs locales/*.json
```

## GitHub Release Assets

`dist/release/github/GenInterfaceJP-<version>.zip` expands to a single folder.

```text
GenInterfaceJP-<version>/
  Gen Interface JP/           # 8 TTFs
  Gen Interface JP Display/   # 8 TTFs
  Gen Interface JP Variable/
    GenInterfaceJP-Variable.ttf
  OFL.txt
```

The Variable folder contains the three-axis build from
`dist/variable/micro/GenInterfaceJP-VF.ttf`. Both static families retain
their existing paths.

The asset filename embeds the version so each release can be linked
unambiguously even after a newer "latest" lands.

Web delivery flows through the npm package below; full single-file WOFF2
is intentionally not redistributed.

### Publishing

Run `make release` to produce both ZIP files, then upload them to a GitHub
Release with the `gh` CLI:

```bash
# Create a new release
gh release create v<version> dist/release/github/GenInterfaceJP-<version>.zip \
  dist/release/github/GenInterfaceJP-<version>-check.zip \
  --title "Gen Interface JP v<version>" \
  --notes "Release notes..."

# Or attach to an existing (e.g. draft) release
gh release upload v<version> dist/release/github/*.zip --clobber
```

A draft can be created up front and assets attached afterwards:

```bash
gh release create v<version> --draft --target main \
  --title "Gen Interface JP v<version>" --notes "..."
make release
gh release upload v<version> dist/release/github/*.zip --clobber
# Review on the GitHub UI, then "Publish release"
```

The site download button defaults to:

```text
https://github.com/yamatoiizuka/gen-interface-jp/releases/download/v<version>/GenInterfaceJP-<version>.zip
```

Use `VITE_DOWNLOAD_URL` and `VITE_DOWNLOAD_LABEL` when building the site to
override the URL or label.

## Web Font Hosting

Web font files are written to an npm package root and to a mirrored Pages
directory:

```text
dist/release/npm/
  package.json
  index.js
  check/                 # Offline checker, including coverage.json
  client.js
  warnings.js
  client.d.ts
  cli.js
  LICENSE
  README.md
  OFL.txt
  variable.css
  all.css
  100.css ... 800.css
  display-100.css ... display-800.css
  cdn/all.css
  cdn/variable.css
  cdn/100.css ... cdn/800.css
  cdn/display-100.css ... cdn/display-800.css
  w/normal/.../*.woff2
  w/display/.../*.woff2
  w/variable/*.woff2

dist/release/webfonts/
  gen-interface-jp/
    variable.css
    all.css
    100.css ... 800.css
    display-100.css ... display-800.css
    cdn/all.css
    cdn/variable.css
    cdn/100.css ... cdn/800.css
    cdn/display-100.css ... cdn/display-800.css
    w/normal/.../*.woff2
    w/display/.../*.woff2
    w/variable/*.woff2
```

The variable entry points share 132 subsets under `w/variable/`.
The package manifest lists them in `variable.subsets` in CSS order.
`all.css` and the original manifest totals still cover only the static fonts.
We keep `all.css` and `cdn/all.css` for existing sites. For new projects,
load only the static weights you need or use `variable.css` on its own.

For static hosting, copy `dist/release/webfonts/gen-interface-jp/` to the
public directory. For example, load Regular from `/webfonts/gen-interface-jp/400.css`.

After publishing `dist/release/npm/` to npm, you can load individual static
weights from jsDelivr.

```html
<link
  rel="stylesheet"
  href="https://cdn.jsdelivr.net/npm/gen-interface-jp@latest/cdn/400.css"
/>
<link
  rel="stylesheet"
  href="https://cdn.jsdelivr.net/npm/gen-interface-jp@latest/cdn/display-400.css"
/>
```

For the variable font, use a single stylesheet.

```html
<link
  rel="stylesheet"
  href="https://cdn.jsdelivr.net/npm/gen-interface-jp@latest/cdn/variable.css"
/>
```

The plain `.css` files keep relative WOFF2 URLs, so npm installs and
self-hosted copies only need to keep the CSS files and `w/` together at the
package root. The `cdn/*.css` files rewrite those WOFF2 URLs to absolute,
version-pinned jsDelivr URLs for direct CDN linking and for crawlers that
resolve CSS relative URLs incorrectly.
