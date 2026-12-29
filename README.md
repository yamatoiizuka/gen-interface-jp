# Gen Interface JP

English | [日本語](README.ja.md)

Gen Interface JP is a typeface designed for digital interfaces that aims to harmonize Latin script with Japanese. Blending [Inter](https://github.com/rsms/inter) with [Noto Sans JP](https://github.com/notofonts/noto-cjk), it ensures consistent readability across multiple languages.

[Download TTF](https://github.com/yamatoiizuka/gen-interface-jp/releases/latest) · [Use Web Fonts](#web-fonts) · [Check Characters](#check-translation-files-offline) · [Subset TTF](#ttf-subsets-for-open-graph-images-and-embedded-uis)

## Overview

### 2 Families + Variable

| Font | Use |
| --- | --- |
| **Gen Interface JP** (Normal) | Buttons, menus, and body text |
| **Gen Interface JP Display** | Headings and titles |
| **Gen Interface JP Variable** | Includes Normal and Display, plus an axis for Japanese typesetting |

### 8 Static Weights

Normal and Display each come in eight weights.

- 100: Thin
- 200: ExtraLight
- 300: Light
- 400: Regular
- 500: Medium
- 600: SemiBold
- 700: Bold
- 800: ExtraBold

### 3 Variable Axes

Variable lets you adjust punctuation width and vary the weight continuously.

- wght: Weight (100–800)
- opsz: Optical Size (8–32)
- PNWD: Punctuation Width (50–100)

Optical size 14 corresponds to Normal and 32 to Display.
In horizontal text, both static families match a punctuation width of 83.

## Desktop Fonts

1. Download the ZIP file from **Assets** on the [latest release](https://github.com/yamatoiizuka/gen-interface-jp/releases/latest) page and unzip it.
2. Open the folder named after the font you want and install the `.ttf` files you need.
3. Select the font in your app’s font menu.

For example, to use Normal Regular for body text and Display ExtraBold for
headings, install these two files.

- `Gen Interface JP/GenInterfaceJP-Regular.ttf`
- `Gen Interface JP Display/GenInterfaceJPDisplay-ExtraBold.ttf`

In apps that support variable fonts, one file gives you control over
[all three axes](#3-variable-axes).

- `Gen Interface JP Variable/GenInterfaceJP-Variable.ttf`

## Web Fonts

Add the `<link>` tags for your chosen fonts to the `<head>` of your page.

### Gen Interface JP

```html
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/gen-interface-jp@latest/cdn/400.css">
```

```css
body {
  font-family: "Gen Interface JP", sans-serif;
  font-weight: 400;
}
```

### Gen Interface JP Display

```html
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/gen-interface-jp@latest/cdn/display-800.css">
```

```css
h1,
h2 {
  font-family: "Gen Interface JP Display", sans-serif;
  font-weight: 800;
}
```

### Gen Interface JP Variable

```html
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/gen-interface-jp@latest/cdn/variable.css">
```

```css
body {
  font-family: "Gen Interface JP Variable", sans-serif;
  font-weight: 450; /* Weight (100–800) */
  font-optical-sizing: none;
  font-variation-settings:
    "opsz" 14, /* Optical size (8–32) */
    "PNWD" 83; /* Punctuation width (50–100, uppercase PNWD) */
}
```

## npm and Self-hosting

### npm

```sh
npm install gen-interface-jp
```

If your bundler supports CSS imports, include only the lines for the fonts you use.

```js
import "gen-interface-jp/400.css";          // Normal (400)
import "gen-interface-jp/display-800.css";  // Display (800)
import "gen-interface-jp/variable.css";     // Variable
```

### Self-hosting

After [installing with npm](#npm), open `node_modules/gen-interface-jp/`.
Copy the CSS files you need from the package root and the matching fonts
under `w/`. Keep their relative paths intact. The CSS files under `cdn/`
point to jsDelivr.

For example, to serve Variable from `/fonts/gen-interface-jp/`, copy
`variable.css`, the entire `w/variable/` directory, and `OFL.txt` into
your web root as shown below.

```text
fonts/gen-interface-jp/
  variable.css
  w/
    variable/
      000.woff2
      001.woff2
      ...
  OFL.txt
```

```html
<link rel="stylesheet" href="/fonts/gen-interface-jp/variable.css">
```

### Entry Points

For static fonts, replace `400` in either filename with any of the
[eight static weights](#8-static-weights).

| npm / self-hosting | jsDelivr | Fonts |
| --- | --- | --- |
| `400.css` | `cdn/400.css` | Gen Interface JP Regular (400) |
| `display-400.css` | `cdn/display-400.css` | Gen Interface JP Display Regular (400) |
| `variable.css` | `cdn/variable.css` | Gen Interface JP Variable (three axes) |
| `all.css` (**Deprecated**) | `cdn/all.css` (**Deprecated**) | All 16 static faces across both families |

We keep `all.css` and `cdn/all.css` available for existing sites.

## Check translation files offline

Extract `GenInterfaceJP-<version>-check.zip` for the same release as your fonts.
Keep its folder as `tools/gen-interface-jp` in your project. The checker runs on
Node.js 22.17+ (tested on 24) without npm or an API server.

```sh
node tools/gen-interface-jp/check.mjs locales/*.json labels.txt
```

For example, if `locales/ja.json` contains `{"status":{"temperature":"温度≒23℃"}}`,
the checker reports the following on stderr.

```text
locales/ja.json:$["status"]["temperature"]: missing "≒" (U+2252)
```

Run the command before your build in CI. It exits with `0` for complete coverage,
`1` for missing characters or `2` for invalid input such as unreadable files,
malformed UTF-8 or invalid JSON.

- For `.json` files, it checks string values, including nested objects and arrays, and skips keys.
- Other files are UTF-8 text with line numbers. Use `-` for stdin or `--format json -` for JSON on stdin.
- It compares literal Unicode code points, ignoring CR, LF and tabs. It does not test shaping or variation sequences.

By default, the checker uses the character set shared by the 16 static faces and
the variable font. **For embedded devices**, select the same preset as your
firmware, or check the actual TTF if you added or removed characters.

```sh
node tools/gen-interface-jp/check.mjs --preset jis1 "locales/*.json"
node tools/gen-interface-jp/check.mjs --font device.ttf "locales/*.json"
```

The preset check needs no font files. `--font` reads the Unicode cmap (format 4
or 12) directly from the TTF. Use one option per invocation. Quoted globs work
even when the shell leaves them unexpanded.

### Check through npm

With a version that includes this feature installed, use the CLI or the synchronous JavaScript API.

```sh
npx --offline gen-interface-jp check locales/*.json
npx --offline gen-interface-jp check --font device.ttf "locales/*.json"
```

```js
import { check } from "gen-interface-jp";

const { supported, missing, coverage } = check("温度≒23℃");
// false, ["≒"], 5 / 6
check("弌", { preset: "jis1" }).supported; // false
check("弌", { preset: "jis2" }).supported; // true
```

`missing` lists each missing character once in input order. `coverage` is the
fraction of covered code points, counting repetitions. Empty input returns `1`.

## TTF subsets for Open Graph images and embedded UIs

Build a TTF with just the characters you need from any of the 16 static faces.
Use it for Open Graph image titles or for devices with limited storage.

**There is no public server. You run the generator yourself.**
Clone this repository, then generate in Node.js directly or start the bundled
server on your machine or on Cloudflare Workers. After the
[server setup](worker/README.md#server-setup), request a TTF as follows.

```sh
export SUBSET_ORIGIN=http://127.0.0.1:8787
curl -fG "$SUBSET_ORIGIN/display/700.ttf" --data-urlencode 'text=日本語のOGP画像' -o title.ttf
curl -f "$SUBSET_ORIGIN/normal/400.ttf?preset=jis1" -o device.ttf
```

For a small font, pass just the characters you need in `text`. For a complete
Japanese UI, choose one preset. Use `text` to add characters to either preset.

| `preset` | Coverage | Code points |
| --- | --- | ---: |
| `jis1` | Kana, Latin, digits, symbols and JIS level 1 kanji | 4,511 |
| `jis2` | All of `jis1` plus JIS level 2 kanji | 7,901 |

### Call it through npm

The npm `subset()` is an **experimental** client for a server you run.
The package does not generate TTFs by itself. Set `SUBSET_ORIGIN` or pass `origin`.

```js
import { subset } from "gen-interface-jp";

const title = await subset({ family: "display", weight: 700, text: "日本語のOGP画像" });
const ui = await subset({ preset: "jis1" });
```

The result is a TTF as a `Uint8Array`. For partial coverage, `subset()` warns
once and returns the available glyphs. Pass `onMissing(missing, total)` to
handle the warning yourself.

See the [subset API guide](worker/README.md) for direct generation in Node.js
without a server, Make and Open Graph examples, Cloudflare Workers deployment
and the HTTP contract.

## Development

### Quick Start

Use [uv](https://github.com/astral-sh/uv) and Make to build the fonts.
Run these commands from the repository root.

```sh
uv sync --frozen --extra dev
make font
```

The Normal and Display TTFs are written to `dist/ttf/`.

### Build and Test

| Command | Result |
| --- | --- |
| `make font` | Build the static TTFs |
| `make worker-assets` | Stage the 16 TTFs from `make font` and their license for the subset API |
| `make variable` | Build the variable TTFs and WOFF2 files |
| `make webfont` | Build the static web fonts and CSS |
| `make variable-webfont` | Build the variable web fonts and CSS |
| `make release` | Create the TTF zip, npm package, and web font distribution in `dist/release/` |
| `uv run --frozen --extra dev pytest` | Run the Python tests |

## License

The fonts are distributed under the [SIL Open Font License 1.1](https://scripts.sil.org/OFL)
and the source code under the [MIT License](LICENSE).
Files under `vendor/` follow their bundled licenses.
