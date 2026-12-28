# Gen Interface JP

[English](README.md) | 日本語

Gen Interface JP は、デジタルインターフェースのために設計された、欧文と和文の調和を目指す書体です。明快な UI 用書体である [Inter](https://github.com/rsms/inter) に [Noto Sans JP](https://github.com/notofonts/noto-cjk) の和文グリフを合わせ、多言語環境で一貫した読みやすさを実現します。

[Download TTF](https://github.com/yamatoiizuka/gen-interface-jp/releases/latest) · [Use Web Fonts](#web-fonts)

## Overview

### 2 Families + Variable

| フォント | 用途・特徴 |
| --- | --- |
| **Gen Interface JP**（Normal） | ボタン、メニュー、本文 |
| **Gen Interface JP Display** | 見出し、タイトル |
| **Gen Interface JP Variable** | Normal と Display を含み、文字組み用の軸を備える |

### 8 Static Weights

Normal と Display には、それぞれ8種類の太さがあります。

- 100: Thin
- 200: ExtraLight
- 300: Light
- 400: Regular
- 500: Medium
- 600: SemiBold
- 700: Bold
- 800: ExtraBold

### 3 Variable Axes

Variable では、約物幅の調整や、太さの無段階調整ができます。

- wght: 太さ（100–800）
- opsz: オプティカルサイズ（8–32）
- PNWD: 約物幅（50–100）

オプティカルサイズの 14 が Normal、32 が Display に対応します。
どちらの静的版も、横組みの約物幅は 83 相当です。

## Desktop Fonts

1. [最新リリース](https://github.com/yamatoiizuka/gen-interface-jp/releases/latest) の **Assets** から、ZIP ファイルをダウンロードして展開します。
2. 使いたいフォントと同じ名前のフォルダを開き、必要な `.ttf` ファイルをインストールします。
3. アプリのフォント一覧から、インストールしたフォントを選びます。

たとえば、本文に Normal の Regular、見出しに Display の ExtraBold を使う場合は、次の2ファイルを選びます。

- `Gen Interface JP/GenInterfaceJP-Regular.ttf`
- `Gen Interface JP Display/GenInterfaceJPDisplay-ExtraBold.ttf`

バリアブルフォントに対応したアプリなら、次の1ファイルで[3軸](#3-variable-axes)を調整できます。

- `Gen Interface JP Variable/GenInterfaceJP-Variable.ttf`

## Web Fonts

使いたいフォントの `<link>` を HTML の `<head>` に追加します。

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
  font-weight: 450; /* 太さ（100–800） */
  font-optical-sizing: none;
  font-variation-settings:
    "opsz" 14, /* オプティカルサイズ（8–32） */
    "PNWD" 83; /* 約物幅（50–100、PNWD は大文字） */
}
```

## npm and Self-hosting

### npm

```sh
npm install gen-interface-jp
```

CSS のインポートに対応したビルドツールでは、使いたいフォントの行だけを JavaScript に追加します。

```js
import "gen-interface-jp/400.css";          // Normal (400)
import "gen-interface-jp/display-800.css";  // Display (800)
import "gen-interface-jp/variable.css";     // Variable
```

### Self-hosting

[npm でパッケージをインストール](#npm)したら、`node_modules/gen-interface-jp/` を開きます。
直下の CSS と `w/` 内の対応するフォントを、フォルダ構成を保ったままサーバーにコピーします。
`cdn/` 内の CSS は jsDelivr を参照します。

たとえば Variable を `/fonts/gen-interface-jp/` から配信する場合は、`variable.css`、`w/variable/` フォルダ全体、`OFL.txt` を次のように配置します。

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

静的版では、ファイル名の `400` を使いたい[ウェイトの数値](#8-static-weights)に置き換えます。

| npm・セルフホスト | jsDelivr | 読み込むフォント |
| --- | --- | --- |
| `400.css` | `cdn/400.css` | Gen Interface JP Regular (400) |
| `display-400.css` | `cdn/display-400.css` | Gen Interface JP Display Regular (400) |
| `variable.css` | `cdn/variable.css` | Gen Interface JP Variable（3軸） |
| `all.css`（**非推奨**） | `cdn/all.css`（**非推奨**） | 静的版2ファミリーの全16書体 |

`all.css` と `cdn/all.css` は既存サイトとの互換性のために提供しています。

## Development

### Quick Start

[uv](https://github.com/astral-sh/uv) と Make を使います。リポジトリのルートで次のコマンドを実行します。

```sh
uv sync --frozen --extra dev
make font
```

`dist/ttf/` に Normal と Display の TTF が生成されます。

### Build and Test

| コマンド | 内容 |
| --- | --- |
| `make font` | 静的版の TTF を生成 |
| `make variable` | 可変版の TTF と WOFF2 を生成 |
| `make webfont` | 静的版の Web フォントと CSS を生成 |
| `make variable-webfont` | 可変版の Web フォントと CSS を生成 |
| `make release` | `dist/release/` に配布用の ZIP と npm パッケージ、Web 配信用ファイルを生成 |
| `uv run --frozen --extra dev pytest` | Python のテストを実行 |

### Demo Site

見本サイトの開発には、[`.node-version`](.node-version) で指定したバージョンの Node.js を使います。

```sh
npm ci --prefix site
make serve
```

`make site` で `site/dist/` にサイトをビルドします。`make preview` は静的版の TTF とサイトをまとめて生成します。

### Repository

- [フォントの生成](src/font/README.md)
- [Web フォントの分割と配信](src/webfont/README.md)
- [リリースの梱包と公開](src/release/README.md)
- [見本サイト](site/README.md)
- [設計と内部仕様](docs/ARCHITECTURE.ja.md) ・ [コマンド一覧](docs/ARCHITECTURE.ja.md#コマンド)

## License

フォントは [SIL Open Font License 1.1](https://scripts.sil.org/OFL)、ソースコードは [MIT License](LICENSE) で配布しています。
`vendor/` 配下のファイルには、それぞれに同梱のライセンスが適用されます。
