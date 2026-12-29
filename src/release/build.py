#!/usr/bin/env python3
"""Prepare release artifacts for Gen Interface JP.

Outputs:

- dist/release/github/GenInterfaceJP-<version>.zip (Variable + 16 static TTFs)
- dist/release/github/GenInterfaceJP-<version>-check.zip (offline translation checker)
- dist/release/npm/                        (subset webfont package for npm)
- dist/release/webfonts/gen-interface-jp/  (Pages-hosted mirror of the package)

The GitHub zip is the downloadable asset for users who want the TTFs to
install or to feed into other tools (Illustrator / Figma desktop /
bitmap converters). The npm directory is laid out so jsDelivr can serve
/all.css, /variable.css and weight-specific CSS directly from the package
root, plus cdn/*.css variants whose WOFF2 URLs are absolute jsDelivr
URLs for direct CDN linking. Full single-file WOFF2 is intentionally
not redistributed — web delivery flows through the subset package, and
self-hosters can convert TTF→WOFF2 trivially with fontTools or
pyftsubset.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from font.build import DIST_TTF, FAMILIES, ROOT, WEIGHTS
from font.variable_micro import OUTPUT as VARIABLE_TTF
from project_metadata import project_version as read_project_version
from release.coverage import CHECK_FILES, shared_characters, write_checker
from webfont.build import write_minified_css

ROOT_PATH = Path(ROOT)
DIST_TTF_PATH = Path(DIST_TTF)
VARIABLE_FAMILY = "Gen Interface JP Variable"

DEFAULT_WEBFONT_SOURCE = ROOT_PATH / "dist" / "webfont" / "gen-interface-jp"
DEFAULT_RELEASE_DIR = ROOT_PATH / "dist" / "release"
DEFAULT_REPOSITORY = "yamatoiizuka/gen-interface-jp"
NPM_PACKAGE_NAME = "gen-interface-jp"
INTER_OFL = ROOT_PATH / "vendor" / "fonts" / "Inter-4.1" / "LICENSE.txt"


@dataclass(frozen=True)
class ReleaseFile:
    path: Path
    archive_name: str


def project_version() -> str:
    return read_project_version(ROOT_PATH)


def normalized_version(version: str | None) -> str:
    raw = version or os.environ.get("GITHUB_REF_NAME") or project_version()
    return raw[1:] if raw.startswith("v") else raw


def release_tag(version: str) -> str:
    return version if version.startswith("v") else f"v{version}"


def family_files(version: str) -> list[ReleaseFile]:
    """Group the release TTFs by family under the versioned folder."""
    root = f"GenInterfaceJP-{version}"
    files: list[ReleaseFile] = []
    for family in FAMILIES.values():
        family_name = family["familyName"]
        folder_prefix = family["folderPrefix"]
        for _, weight_name, _ in WEIGHTS:
            filename = f"{folder_prefix}-{weight_name}.ttf"
            path = DIST_TTF_PATH / family_name / filename
            files.append(ReleaseFile(path=path, archive_name=f"{root}/{family_name}/{filename}"))
    files.append(
        ReleaseFile(VARIABLE_TTF, f"{root}/{VARIABLE_FAMILY}/GenInterfaceJP-Variable.ttf")
    )
    return files


def require_files(files: list[ReleaseFile]) -> None:
    missing = [str(file.path) for file in files if not file.path.is_file()]
    if missing:
        lines = "\n".join(f"  - {path}" for path in missing)
        raise FileNotFoundError(f"Missing release input files:\n{lines}\nRun: make font variable")


def write_zip(
    path: Path,
    files: list[ReleaseFile],
    inline: dict[str, str] | None = None,
) -> None:
    """Write a zip from on-disk files, optionally adding inline text entries.

    ``inline`` maps archive path → string content. Used to place the OFL
    license text directly into the archive without staging it on disk
    first (it is a generated string composed at release time).
    """
    require_files(files)
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for file in files:
            archive.write(file.path, file.archive_name)
        for arc_name, content in (inline or {}).items():
            archive.writestr(arc_name, content)
    print(f"Wrote {path}")


def require_webfont_package(source: Path) -> None:
    required = [
        source / "all.css",
        source / "manifest.json",
        source / "nam",
        source / "w",
    ]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        lines = "\n".join(f"  - {path}" for path in missing)
        raise FileNotFoundError(f"Missing webfont build outputs:\n{lines}\nRun: make webfont")


def copy_webfont_package(source: Path, out_dir: Path, *, include_nam: bool = True) -> None:
    require_webfont_package(source)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(source, out_dir)
    if not include_nam:
        shutil.rmtree(out_dir / "nam", ignore_errors=True)
    print(f"Wrote {out_dir}")


def add_variable_webfont(source: Path, out_dir: Path) -> None:
    """Package the ordered Micro subsets without changing the static all.css."""
    index = source / "subsets.json"
    if not index.is_file():
        raise FileNotFoundError(f"Missing {index}\nRun: make variable-webfont")
    slices = json.loads(index.read_text(encoding="utf-8"))
    if not slices:
        raise ValueError(f"Empty subset list in {index}")

    target = out_dir / "w" / "variable"
    target.mkdir(parents=True)
    entries = []
    for item in slices:
        name = f"{item['index']:03d}.woff2"
        path = target / name
        shutil.copyfile(source / name, path)
        entries.append({
            "family": VARIABLE_FAMILY,
            "weight": "100 800",
            "path": path.relative_to(out_dir).as_posix(),
            "unicodeRange": item["unicodeRange"],
            "codepoints": item["codepoints"],
            "bytes": path.stat().st_size,
        })

    # The variable font has its own slicing plan. Keep the existing static
    # file counts and per-weight metadata scoped to all.css.
    manifest_path = out_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["variable"] = {
        "family": VARIABLE_FAMILY,
        "css": write_minified_css(out_dir / "variable.css", entries),
        "subsets": entries,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ofl_text() -> str:
    inter_license = INTER_OFL.read_text(encoding="utf-8")
    _, ofl_body = inter_license.split("\n\n", 1)
    copyright_lines = [
        "Copyright 2026 The Gen Interface JP Project Authors (https://github.com/yamatoiizuka/gen-interface-jp)",
        "Copyright (c) 2016 The Inter Project Authors (https://github.com/rsms/inter)",
        "Copyright 2014-2021 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'",
    ]
    return "\n".join(copyright_lines) + "\n\n" + ofl_body


def write_npm_license_files(out_dir: Path) -> None:
    (out_dir / "OFL.txt").write_text(ofl_text(), encoding="utf-8")


def cdn_base_url(version: str) -> str:
    return f"https://cdn.jsdelivr.net/npm/{NPM_PACKAGE_NAME}@{version}/"


def css_with_cdn_urls(css: str, version: str) -> str:
    return css.replace('url("./w/', f'url("{cdn_base_url(version)}w/')


def write_cdn_css_files(out_dir: Path, version: str) -> list[Path]:
    """Write CDN-specific CSS entrypoints next to the self-host CSS files.

    The source CSS keeps relative `./w/...` URLs so npm installers and
    self-hosters can copy the package anywhere. The CDN variants point
    at the exact version on jsDelivr, matching the Google Fonts hosted
    CSS shape and avoiding bad relative-URL resolution by crawlers.
    """
    written: list[Path] = []
    cdn_dir = out_dir / "cdn"
    if cdn_dir.exists():
        shutil.rmtree(cdn_dir)
    cdn_dir.mkdir(parents=True, exist_ok=True)
    for source in sorted(out_dir.glob("*.css")):
        target = cdn_dir / source.name
        target.write_text(
            css_with_cdn_urls(source.read_text(encoding="utf-8"), version),
            encoding="utf-8",
        )
        written.append(target)
    return written


def write_npm_readme(out_dir: Path) -> None:
    base_url = cdn_base_url("latest")
    weights = "\n".join(f"- {weight}: {name}" for weight, name, _ in WEIGHTS)
    content = f"""# Gen Interface JP

Gen Interface JP pairs Inter with Noto Sans JP for Japanese and Latin text
in digital interfaces. This package includes CSS and WOFF2 subsets for the web.

## Overview

### 2 Families + Variable

| Font | Use |
| --- | --- |
| **Gen Interface JP** (Normal) | Body text and UI |
| **Gen Interface JP Display** | Headings and display text |
| **{VARIABLE_FAMILY}** | Includes Normal and Display, plus an axis for Japanese typesetting |

### 8 Static Weights

{weights}

### 3 Variable Axes

- wght: Weight (100–800)
- opsz: Optical Size (8–32)
- PNWD: Punctuation Width (50–100)

## Web Fonts

For Normal and Display, load only the weights you use. For Variable,
a single stylesheet covers all three axes.

### npm

```sh
npm install {NPM_PACKAGE_NAME}
```

If your bundler supports CSS imports, include only the lines for the fonts you use.

```js
import "{NPM_PACKAGE_NAME}/400.css";          // Normal (400)
import "{NPM_PACKAGE_NAME}/display-800.css";  // Display (800)
import "{NPM_PACKAGE_NAME}/variable.css";     // Variable
```

### jsDelivr

Use the `cdn/*.css` files when linking directly from jsDelivr. To load
Normal at 400 and Display at 800, add these links to the `<head>` of your page.

```html
<link rel="stylesheet" href="{base_url}cdn/400.css">
<link rel="stylesheet" href="{base_url}cdn/display-800.css">
```

For Variable, use this link on its own.

```html
<link rel="stylesheet" href="{base_url}cdn/variable.css">
```

### Self-hosting

Copy the plain CSS files you need and keep the `w/` directory alongside them.
For example, `400.css` loads `./w/normal/400/000.woff2` relative to the stylesheet.
The `cdn/*.css` files use absolute jsDelivr URLs for the WOFF2 files
from the same release.

## Check translations offline

Use Node.js 22.17+ with the package installed. The default check reads local
data for all 16 static faces and the variable font. Choose a UI preset with
`--preset` or check a specific TTF with `--font`. These checks run offline.

```sh
npx --offline gen-interface-jp check locales/*.json labels.txt
npx --offline gen-interface-jp check --preset jis1 "locales/*.json"
npx --offline gen-interface-jp check --font device.ttf "locales/*.json"
```

Only string values count in JSON, including nested arrays and objects.
For plain UTF-8 text the CLI reports line numbers. Use `-` for stdin or
`--format json -` for JSON on stdin. Exit codes are 0 for complete coverage,
1 for missing characters and 2 for invalid input.

```js
import {{ check }} from "gen-interface-jp";

const result = check("温度≒23℃");
// {{ supported: false, missing: ["≒"], coverage: 5 / 6 }}
const ui = check("温度と湿度", {{ preset: "jis1" }});
check("おんど 23℃", {{ preset: "kana" }}).supported; // true
check("Café 50%", {{ preset: "latin" }}).supported; // true
```

`missing` lists each missing character once in input order. `coverage`
counts repeated code points and returns 1 for empty text. CR, LF and tabs are
ignored. The checker compares literal code points. It cannot verify fallback
or shaping. `--font` reads Unicode cmap format 4 or 12 directly from the TTF.

## Dynamic TTF subsets (experimental)

The [subset server](https://github.com/yamatoiizuka/gen-interface-jp/blob/main/worker/README.md)
holds the source fonts and runs HarfBuzz. Choose a self-hosted Node.js server
or a Cloudflare Worker. There is no default public endpoint. Set `SUBSET_ORIGIN`
or pass `origin` explicitly, for example `http://127.0.0.1:8787` without a path.
For HTTP errors, read `error.status` and the server's reason in `error.message`.

```js
import {{ subset }} from "{NPM_PACKAGE_NAME}";

const font = await subset({{
  family: "display", weight: 700, text: "日本語のOGP画像",
}});
```

The result is a TTF as a `Uint8Array`. The CLI uses the same server.
If the server reports missing characters in `text`, `subset()` warns once
with `console.warn` and returns the available glyphs. The CLI writes
the warning to stderr. Use the offline check to fail CI on missing characters.

To handle missing characters yourself, pass `onMissing(missing, total)`.
It replaces the warning and receives the first 16 distinct missing characters
and their total count. Pass `onMissing: () => {{}}` to silence the warning.

```sh
export SUBSET_ORIGIN=http://127.0.0.1:8787
npx {NPM_PACKAGE_NAME} subset --text "日本語のOGP画像" --family display --weight 700 -o title.ttf
npx {NPM_PACKAGE_NAME} subset --preset kana -o kana.ttf
npx {NPM_PACKAGE_NAME} subset --preset latin -o latin.ttf
npx {NPM_PACKAGE_NAME} subset --preset jis1 -o ui.ttf
```

Choose one preset. All four include digits, spaces and punctuation.

- `kana` covers hiragana, katakana, halfwidth kana and Japanese punctuation.
- `latin` covers Latin letters, including accented and fullwidth letters, combining marks and Western punctuation.
- `jis1` includes both, additional symbols and JIS X 0208 level 1 kanji.
- `jis2` includes all of `jis1` and level 2 kanji.

Add individual characters with `text`, or supply only the text you need.
A server with prebuilt presets can return the same TTF when all supported
characters in `text` already belong to the preset.

```js
const kana = await subset({{ preset: "kana", text: "温度" }});
const latin = await subset({{ preset: "latin" }});
const ui = await subset({{ preset: "jis1" }});
const extended = await subset({{ preset: "jis2", text: "𠮷" }});
const labels = await subset({{ text: "温度：℃0123456789" }});
```

For a UTF-8 file use
`--input labels.txt` or pipe stdin to `--input -`. Up to 256 code points use GET and
appear in the URL. Longer text uses POST (512 KiB maximum). Presets
and POST require support on the server. Send private text only to a trusted service.

## CSS Examples

### Gen Interface JP

```css
body {{
  font-family: "Gen Interface JP", sans-serif;
  font-weight: 400;
}}
```

### Gen Interface JP Display

```css
h1,
h2 {{
  font-family: "Gen Interface JP Display", sans-serif;
  font-weight: 800;
}}
```

### {VARIABLE_FAMILY}

```css
body {{
  font-family: "{VARIABLE_FAMILY}", sans-serif;
  font-weight: 450; /* Weight (100–800) */
  font-optical-sizing: none;
  font-variation-settings:
    "opsz" 14, /* Optical size (8–32) */
    "PNWD" 83; /* Punctuation width (50–100, uppercase PNWD) */
}}
```

## Entry Points

For static fonts, replace `400` in either filename with any of the
[eight static weights](#8-static-weights).

| npm / self-hosting | jsDelivr | Fonts |
| --- | --- | --- |
| `400.css` | `cdn/400.css` | Gen Interface JP Regular (400) |
| `display-400.css` | `cdn/display-400.css` | Gen Interface JP Display Regular (400) |
| `variable.css` | `cdn/variable.css` | {VARIABLE_FAMILY} (three axes) |
| `all.css` (**Deprecated**) | `cdn/all.css` (**Deprecated**) | All 16 static faces across both families |

We keep `all.css` and `cdn/all.css` available for existing sites.

## License

Fonts are under the SIL Open Font License 1.1 (see `OFL.txt`).
The checker, client and CLI use the MIT license (see `LICENSE`).
"""
    (out_dir / "README.md").write_text(content, encoding="utf-8")


def write_npm_package(out_dir: Path, version: str, repository: str, characters: str) -> None:
    write_checker(out_dir / "check", characters)
    shutil.copyfile(Path(__file__).with_name("index.js"), out_dir / "index.js")
    # The API host owns the TTFs and Wasm.
    client_files = ["client.js", "client.d.ts", "cli.js", "warnings.js"]
    for name in client_files:
        shutil.copy(ROOT_PATH / "worker" / "src" / name, out_dir / name)
    shutil.copyfile(ROOT_PATH / "LICENSE", out_dir / "LICENSE")
    package = {
        "name": NPM_PACKAGE_NAME,
        "version": version,
        "description": "Gen Interface JP web fonts, offline character checks and TTF subset API client",
        "type": "module",
        "main": "./index.js",
        "types": "./client.d.ts",
        "bin": {NPM_PACKAGE_NAME: "./cli.js"},
        "style": "all.css",
        "files": [
            "index.js",
            "check",
            *client_files,
            "LICENSE",
            "*.css",
            "cdn",
            "manifest.json",
            "README.md",
            "OFL.txt",
            "w",
        ],
        "repository": {
            "type": "git",
            "url": f"git+https://github.com/{repository}.git",
        },
        "homepage": f"https://github.com/{repository}",
        "license": "(OFL-1.1 AND MIT)",
        "engines": {"node": ">=22.17.0"},
        "sideEffects": ["**/*.css"],
    }
    (out_dir / "package.json").write_text(
        json.dumps(package, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def asset_filename(version: str) -> str:
    """Asset filename for the GitHub Release zip.

    Embeds the version so a downloaded archive carries its identity in
    the filename itself (and so a v0.1.1 site build can link at the
    exact zip that matches the running font).
    """
    return f"GenInterfaceJP-{version}.zip"


def checker_filename(version: str) -> str:
    return f"GenInterfaceJP-{version}-check.zip"


def github_asset_urls(repository: str, tag: str, version: str) -> dict[str, str]:
    """Stable URLs for the GitHub Release asset.

    Only the tag-specific URL is exposed because the asset filename
    embeds the version: ``releases/latest/download/<filename>`` only
    resolves while the current "latest" release happens to ship that
    exact filename, so a versioned filename and a tag-pinned URL go
    together — older site builds keep pointing at the asset they were
    built against, even after a newer release becomes "latest".
    """
    base = f"https://github.com/{repository}/releases/download/{tag}"
    return {
        "bundle": f"{base}/{asset_filename(version)}",
        "checker": f"{base}/{checker_filename(version)}",
    }


def build_release(args: argparse.Namespace) -> dict:
    version = normalized_version(args.version)
    tag = release_tag(version)
    release_dir = args.output.resolve()
    github_dir = release_dir / "github"
    npm_dir = release_dir / "npm"
    webfont_out = release_dir / "webfonts" / "gen-interface-jp"

    # The desktop ZIP ships TTFs only. Web delivery (subset WOFF2 chunks
    # behind unicode-range) flows through the npm package below; full
    # WOFF2 single-file is intentionally not redistributed (anyone
    # self-hosting can convert TTF→WOFF2 trivially, and the subset
    # delivery is the recommended path on the web).
    #
    # OFL.txt is added inline alongside the family folders at the version-rooted
    # archive directory so anyone unzipping the bundle has the license
    # immediately at hand (matches OFL §2's "include this license"
    # requirement for redistribution).
    archive_root = f"GenInterfaceJP-{version}"
    fonts = family_files(version)
    require_files(fonts)
    characters = shared_characters(file.path for file in fonts)
    write_zip(
        github_dir / asset_filename(version),
        fonts,
        inline={f"{archive_root}/OFL.txt": ofl_text()},
    )
    source = args.webfont_source.resolve()
    for out_dir in (npm_dir, webfont_out):
        copy_webfont_package(source, out_dir, include_nam=out_dir == webfont_out)
        add_variable_webfont(VARIABLE_TTF.parent / "webfont", out_dir)
        write_cdn_css_files(out_dir, version)
    write_npm_license_files(npm_dir)
    write_npm_readme(npm_dir)
    write_npm_package(npm_dir, version, args.repository, characters)

    # Use the very same checker and data for users who do not install npm packages.
    check_root = f"{archive_root}-check"
    write_zip(
        github_dir / checker_filename(version),
        [ReleaseFile(npm_dir / "check" / name, f"{check_root}/{name}") for name in CHECK_FILES]
        + [ReleaseFile(npm_dir / name, f"{check_root}/{name}") for name in ("LICENSE", "OFL.txt")],
    )

    manifest = {
        "version": version,
        "tag": tag,
        "githubRepository": args.repository,
        "githubReleaseAssets": github_asset_urls(args.repository, tag, version),
        "webfonts": {
            "npmPackage": "npm",
            "npmAllCss": "npm/all.css",
            "npmAllCdnCss": "npm/cdn/all.css",
            "npmVariableCss": "npm/variable.css",
            "npmVariableCdnCss": "npm/cdn/variable.css",
            "staticAllCss": "webfonts/gen-interface-jp/all.css",
            "staticAllCdnCss": "webfonts/gen-interface-jp/cdn/all.css",
            "staticVariableCss": "webfonts/gen-interface-jp/variable.css",
            "staticVariableCdnCss": "webfonts/gen-interface-jp/cdn/variable.css",
        },
    }
    manifest_path = release_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {manifest_path}")
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", help="Release version. Defaults to GITHUB_REF_NAME or pyproject.toml.")
    parser.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPOSITORY), help="GitHub owner/repo for release URLs.")
    parser.add_argument("--output", type=Path, default=DEFAULT_RELEASE_DIR, help="Release output directory.")
    parser.add_argument("--webfont-source", type=Path, default=DEFAULT_WEBFONT_SOURCE, help="Built static webfont directory.")
    return parser.parse_args()


def main() -> None:
    build_release(parse_args())


if __name__ == "__main__":
    main()
