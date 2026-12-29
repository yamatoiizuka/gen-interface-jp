# Gen Interface JP

[English](README.md) | 日本語

Gen Interface JP は、デジタルインターフェースのために設計された、欧文と和文の調和を目指す書体です。明快な UI 用書体である [Inter](https://github.com/rsms/inter) に [Noto Sans JP](https://github.com/notofonts/noto-cjk) の和文グリフを合わせ、多言語環境で一貫した読みやすさを実現します。

[Download TTF](https://github.com/yamatoiizuka/gen-interface-jp/releases/latest) · [Use Web Fonts](#web-fonts) · [Check Characters](#翻訳ファイルの収録文字チェック) · [Subset TTF](#ogp画像と組み込み向けのttfサブセット)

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

## 翻訳ファイルの収録文字チェック

製品に使うフォントと同じ版の `GenInterfaceJP-<version>-check.zip` を展開し、
フォルダを `tools/gen-interface-jp` としてプロジェクトに置きます。検査には Node.js 22.17 以上を使います
（動作確認は Node.js 24）。npmとAPIサーバーは不要です。

```sh
node tools/gen-interface-jp/check.mjs locales/*.json labels.txt
```

例えば `locales/ja.json` に `{"status":{"temperature":"温度≒23℃"}}` がある場合、
未収録文字を標準エラー出力に表示します。

```text
locales/ja.json:$["status"]["temperature"]: missing "≒" (U+2252)
```

このコマンドをCIのビルド前に実行します。終了コードは、全文字収録なら `0`、未収録文字があれば `1`、
ファイルの読み込み失敗、不正なUTF-8やJSONなどの入力エラーは `2` です。

- `.json` は入れ子や配列内の文字列値を検査します。キー名は対象外です。
- その他のファイルはUTF-8テキストとして行ごとに検査します。標準入力は `-`、JSONの標準入力は `--format json -` で指定します。
- 改行（CR、LF）とタブを除き、入力の各コードポイントを照合します。異体字や組み合わせた文字の描画までは検証しません。

既定では静的16書体と可変版に共通する全収録文字を検査します。
**組み込み用に文字を絞った場合**は、端末と同じプリセットを指定します。
文字を追加・削除している場合は、実際に載せるTTFを指定してください。

```sh
node tools/gen-interface-jp/check.mjs --preset jis1 "locales/*.json"
node tools/gen-interface-jp/check.mjs --font device.ttf "locales/*.json"
```

`--preset` はフォント本体なしで使えます。`--font` はTTFのUnicode cmap（形式4または12）を直接読みます。
この2つは併用できません。シェルが展開しない `"locales/*.json"` もCLI側で展開します。

### npmから検査する

この機能を含む版をインストール済みなら、同じ検査を次のコマンドで実行できます。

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

`missing` は未収録文字を出現順に重複なく返します。
`coverage` は繰り返しを含む検査対象のうち、収録されている文字の割合です。対象が空なら `1` を返します。

## OGP画像と組み込み向けのTTFサブセット

静的16書体から、必要な文字だけを収録したTTFを作れます。OGP画像の見出しや、
容量の限られた組み込み機器の表示に向いています。

**公開サーバーはありません。生成は自分の環境で動かします。**
このリポジトリをcloneし、Node.jsで直接生成するか、同梱のサーバーを手元のマシンや
Cloudflare Workersで起動します。[準備の手順](worker/README.ja.md#生成側の準備)に沿って
サーバーを起動すると、次のようにTTFを取得できます。

```sh
export SUBSET_ORIGIN=http://127.0.0.1:8787
curl -fG "$SUBSET_ORIGIN/display/700.ttf" --data-urlencode 'text=日本語のOGP画像' -o title.ttf
curl -f "$SUBSET_ORIGIN/normal/400.ttf?preset=jis1" -o device.ttf
```

ファイルを小さくするには、必要な文字だけを `text` に指定します。
日本語UI一式が必要なら、次のプリセットを1つ選びます。どちらにも `text` で文字を追加できます。

| `preset` | 収録範囲 | 文字数 |
| --- | --- | ---: |
| `jis1` | かな・欧文・数字・記号＋JIS第1水準漢字 | 4,511 |
| `jis2` | `jis1` の全収録文字＋JIS第2水準漢字 | 7,901 |

### npmから呼び出す

npmの `subset()` は、自分で起動したサーバーに接続するクライアントです（**試験提供中**）。
パッケージ単体ではTTFを生成しません。接続先は `SUBSET_ORIGIN` か `origin` で指定します。

```js
import { subset } from "gen-interface-jp";

const title = await subset({ family: "display", weight: 700, text: "日本語のOGP画像" });
const ui = await subset({ preset: "jis1" });
```

戻り値はTTFの `Uint8Array` です。一部が未収録のときは1回だけ警告し、収録文字で作ったTTFを返します。
`onMissing(missing, total)` を指定すると、警告を自分で処理できます。

[サブセットAPIのガイド](worker/README.ja.md)に、サーバーを使わないNode.jsでの直接生成、
MakeやOGP生成の例、Cloudflare Workersへの配備手順、HTTP仕様があります。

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
| `make worker-assets` | `make font` で生成した静的16書体とライセンスをサブセットAPI用に配置 |
| `make variable` | 可変版の TTF と WOFF2 を生成 |
| `make webfont` | 静的版の Web フォントと CSS を生成 |
| `make variable-webfont` | 可変版の Web フォントと CSS を生成 |
| `make release` | `dist/release/` に配布用の ZIP と npm パッケージ、Web 配信用ファイルを生成 |
| `uv run --frozen --extra dev pytest` | Python のテストを実行 |

## License

フォントは [SIL Open Font License 1.1](https://scripts.sil.org/OFL)、ソースコードは [MIT License](LICENSE) で配布しています。
`vendor/` 配下のファイルには、それぞれに同梱のライセンスが適用されます。
