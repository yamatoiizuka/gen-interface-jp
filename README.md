# Gen Interface JP

English | [日本語](README.ja.md)

[![](https://data.jsdelivr.com/v1/package/npm/gen-interface-jp/badge)](https://www.jsdelivr.com/package/npm/gen-interface-jp)

Gen Interface JP is a typeface designed for digital interfaces that aims to harmonize Latin script with Japanese. Blending [Inter](https://github.com/rsms/inter) with [Noto Sans JP](https://github.com/notofonts/noto-cjk), it ensures consistent readability across multiple languages.

[Download TTF](https://github.com/yamatoiizuka/gen-interface-jp/releases/latest) · [Use Web Fonts](#web-fonts)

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

## TTF subsets and character checks

Two tools support Open Graph images and embedded devices.

- **TTF subsets**: build a TTF with just the characters you need from any of the 16 static faces.
- **Character checks**: find characters the font lacks in translation files and labels, offline.

Subsetting has no public server. Clone this repository and run it yourself.
See the [subset and check guide](worker/README.md) for usage.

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

## References

- [Noto Sans JP](https://github.com/notofonts/noto-cjk)
- [Inter](https://github.com/rsms/inter)
