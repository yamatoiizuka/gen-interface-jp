# TTFサブセットと収録文字チェック

[English](README.md) | 日本語

OGP画像や組み込み機器向けの2つのツールです。

- **TTFサブセット**: NormalとDisplayの静的16書体から、必要な文字だけを収録したTTFを生成します。
- **収録文字チェック**: 翻訳ファイルやラベルに未収録の文字がないかを、オフラインで検査します。

サブセットの生成に公開サーバーはありません。このリポジトリをcloneし、自分の環境で動かします。
収録文字チェックだけなら、cloneもサーバーも不要です。

1. [文字の指定](#文字の指定)
2. [セットアップ](#セットアップ)
3. [生成する](#生成する)（Node.js、HTTPサーバー、Cloudflare Workers）
4. [サーバーから取得する](#サーバーから取得する)（curl、npm、OGP画像）
5. [収録文字チェック](#収録文字チェック)
6. [HTTP仕様](#http仕様)
7. [テストと計測](#テストと計測)

## 文字の指定

必要な文字を `text` に渡すか、`preset` を1つ選びます。両方を指定すると、プリセットに `text` の文字を追加します。
ファイルを小さくするには `text` だけを使います。

| `preset` | 収録範囲 | 文字数 | Normal 400 |
| --- | --- | ---: | ---: |
| `jis1` | かな・欧文・数字・記号＋JIS X 0208 第1水準漢字2,965字 | 4,511 | 1,554,532 B |
| `jis2` | `jis1` の全収録文字＋第2水準漢字3,390字 | 7,901 | 2,892,740 B |

- 値はバージョン0.9.0の実測です。
- どちらもひらがな・カタカナ・半角カナ、欧文、半角・全角数字、空白、句読点と、
  `¥ ～ — – • € © ® ™ « » ¡ ¿`、改行しない空白（U+00A0）を含みます。
- 書体は `family`（`normal` または `display`）と `weight`（100〜800）で選びます。既定は `normal` の400です。
- 結合文字は、元の文字とNFC合成後の両方を残します。「は」に結合濁点が続くと「ば」も収録します。

## セットアップ

静的16書体を `dist/ttf/` に用意します。同じ版のリリースZIPがあれば、リポジトリのルートで展開して配置します。
`version` は `pyproject.toml` に合わせます。

```sh
version=0.9.0
unzip "GenInterfaceJP-$version.zip"
mkdir -p dist/ttf
cp -R "GenInterfaceJP-$version/Gen Interface JP" "GenInterfaceJP-$version/Gen Interface JP Display" dist/ttf/
```

続けて、生成用のファイルを配置します。

```sh
uv sync --frozen --extra dev
make font            # リリースZIPから配置した場合は不要
make worker-assets
cd worker
npm ci
```

以降のコマンドは `worker/` で実行します。フォントを作り直したら、ルートで `make worker-assets` をやり直します。

## 生成する

| 方法 | 向いている用途 |
| --- | --- |
| [Node.jsで直接生成する](#nodejsで直接生成する) | ビルドスクリプト、非公開の文面、端末用フォントの一括生成 |
| [HTTPサーバーを起動する](#httpサーバーを起動する) | 手元やCIから `curl` やnpmで取得する |
| [Cloudflare Workersに配備する](#cloudflare-workersに配備する) | OGP画像など、アプリから都度取得する |

### Node.jsで直接生成する

サーバーは不要です。戻り値はTTFの `Uint8Array` です。

```js
import { subset } from "./src/node.js";
import { writeFile } from "node:fs/promises";

const ui = await subset({ preset: "jis1" });
const custom = await subset({ preset: "jis1", text: "𠮷" });
const panel = await subset({ text: ["温度", "湿度", "：", "℃", "%"].join("") + "0123456789" });
await writeFile("device.ttf", custom);
```

- 入力の長さに上限はなく、文面はプロセスの外に送られません。
- 呼び出し元のスレッドで処理します。大きな入力を並行処理するときは、同時実行数を制限してください。
- `npm run presets` は、2プリセット×16書体の32個を
  `../dist/worker/presets/{jis1|jis2}/{normal|display}/{weight}.ttf` に書き出します。
  端末には、使うTTFと `../dist/worker/presets/OFL.txt` を同梱します。

### HTTPサーバーを起動する

```sh
npm start
# 別のターミナルで実行
curl -fG http://127.0.0.1:8787/display/700.ttf --data-urlencode 'text=日本語のOGP画像' -o title.ttf
```

- 既定ではループバックにだけバインドします。`HOST` と `PORT` で変更できます。
- 既存のサーバーには、`./src/node.js` の `handleRequest(request)` を組み込めます。
- 配備先でも `worker/` と `dist/worker/` の位置関係を保ってください。

### Cloudflare Workersに配備する

```sh
npm run dev            # ローカルで短文のGETを試す
npm run build          # ドライラン
npx wrangler login
```

デプロイのコマンドは、受け付けるリクエストに合わせて1つ選びます。

| コマンド | 受け付けるリクエスト |
| --- | --- |
| `npm run deploy` | 短文GET |
| `npm run deploy:presets` | 短文GETと、プリセットへの文字追加が要らないGET |
| `npm run deploy -- --var LONG_SUBSETS:true` | 短文GET、プリセットの動的生成と文字追加、長文POST |
| `npm run deploy:presets -- --var LONG_SUBSETS:true` | 上のすべて |

- `deploy:presets` は、デプロイ前に32個のTTFを `../dist/worker/assets/_presets/` に生成します。
  `?preset=jis1&text=温度` のように `text` がプリセット内の文字だけなら、`?preset=jis1` と同じTTFを返します。
- 「𠮷」のように、元フォントにあってプリセットにない文字を足すときは `LONG_SUBSETS` が必要です。
- 長文をローカルで試すには `npm run dev -- --var LONG_SUBSETS:true` を使います。
- 元フォントはWorkers Static Assetsから読み込みます。KVとR2は不要です。
- 外部に公開する場合は、利用者の認証やレート制限を配備先で設定してください。

## サーバーから取得する

`SUBSET_ORIGIN` に、起動または配備したサーバーのオリジンを指定します。
パス、クエリ、フラグメントは含めません。

```sh
export SUBSET_ORIGIN=http://127.0.0.1:8787
```

### curlとMake

```sh
curl -fsS "$SUBSET_ORIGIN/normal/400.ttf?preset=jis1" -o device.ttf
curl -fsS "$SUBSET_ORIGIN/OFL.txt" -o OFL.txt
```

画面の文言が決まっていれば、文言と変動する数字などをUTF-8の `labels.txt` にまとめ、その文字だけで生成できます。
標準入力を使う場合は `@-` とします。POSTを受け付けるサーバーが必要です。

```sh
curl -fsS -H 'Content-Type: text/plain; charset=utf-8' --data-binary @labels.txt \
  "$SUBSET_ORIGIN/normal/400.ttf" -o labels.ttf
```

ビルドに組み込むには[Makefileの例](examples/embedded.mk)を使えます。リポジトリのルートで実行します。
`PRESET`（既定は `jis1`）、`INPUT`、`OUTPUT`、`FAMILY`、`WEIGHT` を指定できます。

```sh
make -f worker/examples/embedded.mk PRESET=jis2 OUTPUT=extended.ttf
```

### npm

npmの `subset()` は、このサーバーに接続するクライアントです（**試験提供中**）。
パッケージ単体ではTTFを生成しません。

```js
import { subset } from "gen-interface-jp";

const ui = await subset({ preset: "jis1" });
const custom = await subset({ preset: "jis2", text: "𠮷" });
const title = await subset({ family: "display", weight: 700, text: "日本語のOGP画像" });
```

```sh
npx gen-interface-jp subset --preset jis1 -o device.ttf
npx gen-interface-jp subset --input labels.txt -o labels.ttf
printf '温度23℃' | npx gen-interface-jp subset --input - -o temperature.ttf
```

- 接続先は `origin` でも指定できます。Node.jsでは省略時に `SUBSET_ORIGIN` を使います。ブラウザでは `origin` が必須です。
- 256コードポイントまではGET、それを超えるとPOSTで送ります。GETは文字列がURLに入り、Workersでキャッシュされます。
  非公開の文面には、信頼できるサーバーか[直接生成](#nodejsで直接生成する)を使ってください。
- HTTPエラーでは `error.status` にステータスが、`error.message` にサーバーが返した理由が入ります。
  CLIは、エラーや不正な応答のときに既存の出力ファイルを残します。

### 未収録文字

`subset()` は `text` を元フォントの収録文字と照合します。一部が未収録なら、収録されている文字でTTFを作り、
1回だけ警告します。CLIは標準エラーに警告を出し、TTFを保存して正常終了します。
`onMissing(missing, total)` を指定すると、警告の代わりに1回呼ばれます。

```js
const missing = [];
const font = await subset({ text: "温度≒23℃", onMissing: chars => missing.push(...chars) });
// missing は ["≒"]
```

- HTTP経由では、出現順に重複を除いた先頭16種類と、総種類数 `total` を渡します。直接生成では全種類を渡します。
- 未収録文字でビルドを止めたい場合は、[収録文字チェック](#収録文字チェック)を使います。

### OGP画像に使う

`subset()` の戻り値を `ImageResponse` の `fonts` に渡します。同じ書体で描く固定文や日付も `text` に含めてください。
公開時にOGP画像を生成して保存すると、閲覧時の生成を避けられます。

```jsx
import { ImageResponse } from "next/og";

export function renderTitle(text, data) {
  const name = "Gen Interface JP Display";
  const font = data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength);
  return new ImageResponse(
    <div style={{ fontFamily: name, fontWeight: 700, fontSize: 64 }}>{text}</div>,
    { width: 1200, height: 630, fonts: [{ name, data: font, weight: 700, style: "normal" }] },
  );
}
```

## 収録文字チェック

製品に使うフォントと同じ版の `GenInterfaceJP-<version>-check.zip` を展開し、
フォルダを `tools/gen-interface-jp` としてプロジェクトに置きます。
Node.js 22.17以上で動きます（動作確認はNode.js 24）。npmもサーバーも不要です。

```sh
node tools/gen-interface-jp/check.mjs locales/*.json labels.txt
```

未収録文字は標準エラーに表示します。`locales/ja.json` が `{"status":{"temperature":"温度≒23℃"}}` なら、次のようになります。

```text
locales/ja.json:$["status"]["temperature"]: missing "≒" (U+2252)
```

CIではビルドの前に実行します。終了コードは、すべて収録なら `0`、未収録文字があれば `1`、
ファイルを読めない、不正なUTF-8やJSONなどの入力エラーなら `2` です。

- `.json` は、入れ子や配列内の文字列値を検査します。キー名は対象外です。その他のファイルは、UTF-8テキストとして行ごとに検査します。
- 標準入力は `-`、JSONの標準入力は `--format json -` で指定します。
- 改行（CR、LF）とタブを除く各コードポイントを照合します。異体字や結合した文字の描画までは検証しません。

### 組み込み用のフォントを検査する

既定では、静的16書体と可変版に共通する全収録文字と照合します。
文字を絞った場合は、端末と同じプリセットか、実際に載せるTTFを指定します。この2つは併用できません。

```sh
node tools/gen-interface-jp/check.mjs --preset jis1 "locales/*.json"
node tools/gen-interface-jp/check.mjs --font device.ttf "locales/*.json"
```

`--preset` はフォント本体なしで使えます。`--font` は、TTFのUnicode cmap（形式4または12）を直接読みます。

### npmから検査する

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

`missing` は、未収録文字を出現順に重複なく返します。
`coverage` は、繰り返しを含む検査対象のうち収録されている文字の割合です。対象が空なら `1` です。

## HTTP仕様

```text
GET  /{family}/{weight}.ttf?text=...&preset=...
POST /{family}/{weight}.ttf?preset=...      本文は text/plain のUTF-8
GET  /OFL.txt
```

`text` と `preset` の少なくとも一方を指定します。応答は `font/ttf` です。`HEAD` と `OPTIONS` にも対応します。

| パラメータ | 値 |
| --- | --- |
| `family` | `normal` または `display` |
| `weight` | 100、200、300、400、500、600、700、800 |
| `preset` | `jis1` または `jis2` を1つ |
| `text` | GETでは重複を含め最大256コードポイント。POSTでは本文に最大512 KiB |

POSTの本文は、JSONやフォームに変換せずそのまま送ります。

| ステータス | 原因 |
| --- | --- |
| 400 | 未知のプリセット、パラメータの重複、無効なUTF-8本文 |
| 403 | プリセットの動的生成が無効 |
| 404 | 無効な書体 |
| 405 | POSTが無効 |
| 413 | 容量超過 |
| 415 | POSTの形式違い |
| 422 | プリセットの指定がなく、全文字が未収録 |

一部が未収録の場合は、収録文字だけのTTFを返します。絵文字などは描画側でフォールバックしてください。

| 応答ヘッダー | 内容 |
| --- | --- |
| `X-Subset-Missing` | 未収録文字。最大16種類（例 `U+2252,U+1F60A`） |
| `X-Subset-Missing-Count` | 未収録文字の総種類数 |
| `X-Subset` | `load` は元フォントを読んで生成、`generate` は読み込み済みの書体から生成、`hit` はキャッシュ、`preset` は事前生成済みTTFの配信 |
| `X-Font-Version` | 元フォントのバージョン |

`curl` では `-D -` でヘッダーを表示できます。

## テストと計測

```sh
npm test
npm run --silent benchmark > ../dist/worker/node-cpu.json
npm run --silent benchmark -- "$SUBSET_ORIGIN" > ../dist/worker/http.json
npm run --silent benchmark -- "$SUBSET_ORIGIN" --loads > ../dist/worker/loads.json
npm run --silent benchmark:long > ../dist/worker/long-node.json
npm run --silent benchmark:long -- "$SUBSET_ORIGIN" > ../dist/worker/long-http.json
```

- 引数なしの `benchmark` は、TTFを読み込んだ後の生成処理をNode.jsのスレッドCPU時間で計測します。
  オリジンを渡すと全16書体に4回ずつリクエストし、通信を含む経過時間とRay IDを記録します。
  `--loads` は書体を一巡させ、読み込み済み書体の入れ替えを促します。
- `benchmark:long` は11条件を比較します。オリジンを渡す場合は、サーバーで `LONG_SUBSETS` を有効にしてください。
- 書体を読み込んだかどうかは `X-Subset` で確認します。`preset` は動的生成の計測と分けてください。
- [Workers FreeのCPU上限](https://developers.cloudflare.com/workers/platform/limits/#cpu-time)は1リクエスト10msです。
  超過するとそのリクエストは打ち切られ、エラー1102（`exceededCpu`）になります。固定セットの配信には事前生成版を推奨します。
- WorkersのCPU時間は、`npx wrangler tail --format json` の `event.request.headers["cf-ray"]` か、
  [Workers Logs](https://developers.cloudflare.com/workers/observability/logs/workers-logs/) の `$metadata.rayId` を
  ベンチマークの `ray` と照合して確認します。Workers Logsは整数ミリ秒に切り捨てるので、10msは境界値として扱います。
