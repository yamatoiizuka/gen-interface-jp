# OGP画像、長文、組み込み向けのTTFサブセット

[English](README.md) | 日本語

NormalとDisplayの静的版16書体から、必要なグリフを収録したTTFを作ります。
元フォントと生成処理はAPIサーバー側にあります。ファイルを小さくするには、必要な文字だけを
`text` に指定します。日本語UI向けの `preset` を1つ選び、`text` で文字を追加することもできます。

| `preset` | 収録範囲 | 文字数 | Normal 400 |
| --- | --- | ---: | ---: |
| `jis1` | かな・欧文・数字・記号＋JIS X 0208 第1水準漢字2,965字 | 4,511 | 1,554,532 B |
| `jis2` | `jis1` の全収録文字＋第2水準漢字3,390字 | 7,901 | 2,892,740 B |

上の値はバージョン0.9.0の実測です。どちらもひらがな・カタカナ・半角カナ、欧文、
半角・全角数字、空白、句読点に加え、`¥ ～ — – • € © ® ™ « » ¡ ¿` と改行しない空白（U+00A0）を含みます。
「≒」(U+2252) は元フォントに未収録です。

翻訳ファイルの[収録文字チェック](#翻訳ファイルの収録文字チェック)はオフラインで実行できます。
`check --preset jis1` でプリセットを、`check --font device.ttf` で実際の端末用TTFを検査できます。
どちらもPythonは不要です。

## APIを利用する

npmの `subset` は**試験提供中**で、既定の公開サーバーはありません。
`SUBSET_ORIGIN` にはパスやクエリ、フラグメントを含まないHTTPまたはHTTPSのオリジンを指定します。
以下はローカルの例です。サーバーを用意する場合は[生成側の準備](#生成側の準備)に進んでください。

### コマンドラインから組み込み用TTFを取得する

開発PCやCIで `curl` を使って、第1水準までのTTFを取得する例です。
端末には生成したTTFとライセンスを同梱します。

```sh
export SUBSET_ORIGIN=http://127.0.0.1:8787
curl -fsS "$SUBSET_ORIGIN/normal/400.ttf?preset=jis1" -o device.ttf
curl -fsS "$SUBSET_ORIGIN/OFL.txt" -o OFL.txt
```

画面の文言が決まっていれば、UTF-8の `labels.txt` にその文言と変動する数字などをまとめ、
必要な文字だけで生成できます。ファイルの代わりに標準入力を使う場合は `@-` とします。
この例にはPOST対応のサーバーが必要です。

```sh
curl -fsS -H 'Content-Type: text/plain; charset=utf-8' --data-binary @labels.txt \
  "$SUBSET_ORIGIN/normal/400.ttf" -o labels.ttf
```

ビルドには[Makefileの例](examples/embedded.mk)も使えます。リポジトリのルートで実行します。

```sh
make -f worker/examples/embedded.mk
make -f worker/examples/embedded.mk PRESET=jis2 OUTPUT=extended.ttf
make -f worker/examples/embedded.mk PRESET= INPUT=labels.txt OUTPUT=labels.ttf
```

既定は `jis1` です。`PRESET=` で入力ファイルのみを使い、`FAMILY` と `WEIGHT` で書体を選べます。
取得したTTFは正常な応答を確認してから置き換えます。生成物を保存しておけば、毎回の通信も省けます。

### npmから呼び出す

`subset` クライアントを含む版の `gen-interface-jp` をアプリにインストールします。
このPRを試す場合は、リリース用に作成したローカルの `.tgz` を `npm install` に渡します。
既存のCSSインポートも引き続き使えます。

```js
import { subset } from "gen-interface-jp";

const panel = await subset({ text: "温度：℃0123456789" });
const ui = await subset({ preset: "jis1" });
const custom = await subset({ preset: "jis2", text: "𠮷" });
const text = "日本語のOGP画像と文字組みの工夫";
const data = await subset({ family: "display", weight: 700, text });
```

戻り値はTTFの `Uint8Array` です。`origin` を直接指定する場合は、例えば
`await subset({ origin: "http://127.0.0.1:8787", preset: "jis1" })`
と書きます。Node.jsでは省略時に `SUBSET_ORIGIN` を参照します。ブラウザでは `origin` を指定してください。

npmを使うプロジェクトでは、同じ接続先に対して次のコマンドも使えます。

```sh
npx gen-interface-jp subset --preset jis1 -o device.ttf
npx gen-interface-jp subset --preset jis2 --text "𠮷" -o custom.ttf
npx gen-interface-jp subset --input labels.txt -o labels.ttf
printf '温度23℃' | npx gen-interface-jp subset --input - -o temperature.ttf
```

クライアントは256コードポイントを超えると自動的にPOSTします。短文GETはURLに文字列が入り、
Workersでキャッシュされます。POSTはキャッシュせず、応答に `private, no-store` を設定します。
同じ文字の繰り返しが多い長文もPOSTの本文に入ります。
非公開の文面には信頼できるサーバーか、後述のローカル生成を使ってください。

公開してよいラベルの配列なら、`text: [...new Set(labels)].join("\n")` で重複するラベルをまとめられます。
ラベル単位で扱うと、濁点などの結合文字の並びも保てます。区切りの改行を含めて256コードポイント以内に
収まれば、GETだけを有効にしたWorkerでも使えます。

HTTPエラーのときは `error.status` に数値のステータスが入り、サーバーが返した理由も
`error.message` に含まれます。CLIはエラーや部分応答、TTFのヘッダー不正を検出した場合、
既存の出力ファイルを保持します。

### 未収録文字の警告

`subset()` は生成時に `text` を元フォントの収録文字と照合します。別途 `check()` を呼ぶ必要はありません。
一部が未収録なら、収録されている文字でTTFを作り、1回だけ `console.warn` で通知します。
npmのCLIは標準エラーに警告を表示し、TTFを保存して正常終了します。

```js
const data = await subset({ text: "温度≒23℃" });
// [gen-interface-jp] Missing characters in subset: "≒" (U+2252)
```

未収録文字をプログラムで受け取るには `onMissing(missing, total)` を指定します。
未収録文字があるときだけ、既定の警告に代わって1回呼ばれます。警告を抑えるには空の関数を渡します。

```js
const missing = [];
const font = await subset({
  text: "温度≒23℃",
  onMissing(chars, total) {
    missing.push(...chars);
  },
});
```

HTTP経由では、重複を除いた出現順の先頭16種類までと、未収録の総種類数 `total` を渡します。
Node.jsで直接生成する場合は全種類を渡します。既定の警告には先頭16種類と残りの数を表示します。
改行（CR、LF）とタブは無視します。プリセットは収録済みの文字で構成され、追加の `text` が検査対象です。
欠けた文字があればビルドを止めたい場合は[オフライン検査](#翻訳ファイルの収録文字チェック)を使います。

### OGP生成で使う

上の例の `data` または `subset({ family: "display", weight: 700, text })` の戻り値を `ImageResponse` の `fonts` に渡します。
同じ書体で描画する固定文や日付も `text` に含めてください。
ブログなどでは公開時にOGP画像を生成して保存すると、閲覧時の初回読み込みや再生成を避けられます。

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

## 生成側の準備

リポジトリのルートで、プロジェクト指定のPythonとNode.jsを使います。
同じバージョンのリリースZIPが手元にあれば、次のコマンドで静的16書体を配置し、
後の `make font` を省略できます。`version` は `pyproject.toml` に合わせます。

```sh
version=0.9.0
unzip "GenInterfaceJP-$version.zip"
mkdir -p dist/ttf
cp -R "GenInterfaceJP-$version/Gen Interface JP" "GenInterfaceJP-$version/Gen Interface JP Display" dist/ttf/
```

ソースからビルドする場合は次の手順で進めます。

```sh
uv sync --frozen --extra dev
make font
make worker-assets
cd worker
npm ci
```

以降は `worker/` で実行します。フォントを作り直したら、ルートで再度
`make worker-assets` を実行してください。

短い見出し向けに、`jis1` と同じ4,511字を収録した小型の元フォントも準備します。
必要な文字が重複を除いて256字以内で、すべてが小型版にあるときは、その書体から生成します。
「𠮷」や第2水準の漢字などを含むときは自動で全収録版を使います。指定方法は共通です。

## 1. 自分のサーバーで生成する

### プリセットと任意の文字を使う

リポジトリ内の `./src/node.js` ならHTTPサーバーの起動は不要です。

```js
import { subset } from "./src/node.js";
import { writeFile } from "node:fs/promises";

const ui = await subset({ preset: "jis1" });
const extended = await subset({ preset: "jis2" });
const custom = await subset({ preset: "jis1", text: "𠮷" });
await writeFile("device.ttf", custom);
```

例の `custom` は第1水準までのUI用フォントに「𠮷」を追加します。戻り値はTTFの `Uint8Array` です。
既定は `family: "normal"`、`weight: 400` です。元の文字とNFC合成後の両方を残します。
例えば「は」に結合濁点が続くと「ば」も収録されます。

独自の文字セットは、必要な文字を連結して `text` に渡せます。温湿度計の表示なら次のように書けます。

```js
const labels = ["温度", "湿度", "：", "℃", "%"];
const digits = "0123456789";
const font = await subset({ text: labels.join("") + digits });
```

直接生成ではHTTPの入力上限がなく、文面はプロセスの外に送られません。
呼び出し元のスレッドを使うため、大きな入力を並行処理するときは同時実行数を制限してください。

### 組み込み向けに一括生成する

`npm run presets` で2種類×16書体の計32個のTTFを
`../dist/worker/presets/{jis1|jis2}/{normal|display}/{weight}.ttf` に書き出します。
使用するTTFと `../dist/worker/presets/OFL.txt` を取り出してください。

### HTTPサーバーを起動する

```sh
npm start
# 別のターミナルで実行
curl -fG http://127.0.0.1:8787/display/700.ttf \
  --data-urlencode 'text=日本語のOGP画像' -o title.ttf
```

既定ではループバックにのみバインドします。ホストとポートは `HOST` と `PORT` で設定できます。
既存のサーバーには `./src/node.js` の `handleRequest(request)` を組み込めます。
配備先でも `worker/` と `dist/worker/` の位置関係を維持してください。

## 2. Cloudflare Workersで配信する

```sh
npm run dev
```

ローカルで短文のGETを試せます。同じポートを使う場合はNode版を先に停止してください。

```sh
npm run build
npx wrangler login
```

`build` はドライランです。デプロイ方法は用途に合わせて1つ選択します。

| コマンド | 有効なリクエスト |
| --- | --- |
| `npm run deploy` | 短文GET |
| `npm run deploy:presets` | 短文GETと、プリセットに収録文字の追加が不要なGET |
| `npm run deploy -- --var LONG_SUBSETS:true` | 短文GET、プリセットの動的生成と文字追加、長文POST |

事前生成版はデプロイ前に32個のTTFを `../dist/worker/assets/_presets/` に生成します。
例えば `?preset=jis1&text=温度` は `?preset=jis1` と同じTTFを配信します。
元フォントにもない文字はヘッダーで通知します。動的生成が必要なのは「𠮷」など、
元フォントにあってプリセットにない文字を追加するときです。
両方を有効にするには `npm run deploy:presets -- --var LONG_SUBSETS:true` を使います。
長文のローカル検証には `npm run dev -- --var LONG_SUBSETS:true` を使います。
外部に公開する場合は利用者の認証やレート制限を配備先で設定してください。

デプロイ時に表示されるオリジンを `SUBSET_ORIGIN` に指定します。
元フォントはWorkers Static Assetsから内部で読み込みます。KVとR2の準備は不要です。

## HTTP仕様

`GET /{family}/{weight}.ttf?text=...` または `GET /{family}/{weight}.ttf?preset=jis1` で `font/ttf` を返します。
両パラメータは併用できます。`HEAD` と `OPTIONS` にも対応します。配布用のライセンスは `/OFL.txt` にあります。

| パラメータ | 値 |
| --- | --- |
| family | `normal` または `display` |
| weight | 100、200、300、400、500、600、700、800 |
| preset | `jis1` または `jis2` を1つ。GETとPOSTで共通 |
| text | GETでは重複を含め最大256 Unicodeコードポイント。POSTでは本文にUTF-8で最大512 KiB |

長文は `POST /{family}/{weight}.ttf` に `text/plain` で送ります。本文はJSONやフォームに変換しません。
次の例では `labels.txt` に画面の文言をUTF-8で保存しておきます。

```sh
curl -f 'http://127.0.0.1:8787/normal/400.ttf?preset=jis2' -o device.ttf
curl -f -H 'Content-Type: text/plain; charset=utf-8' --data-binary @labels.txt \
  'http://127.0.0.1:8787/normal/400.ttf?preset=jis1' -o labels.ttf
```

`text` または `preset` の少なくとも一方を指定します。未知のプリセット、重複パラメータ、無効なUTF-8本文は400、
無効な書体は404、容量超過は413、POSTの形式違いは415、プリセットの指定がなく全文字が未収録なら422です。
無効化されたプリセットの動的生成は403、無効化されたPOSTは405です。一部が未収録の場合、収録文字だけを返します。
絵文字などは描画側でフォールバックしてください。

未収録文字があるTTFの応答には `X-Subset-Missing`（例 `U+2252,U+1F60A`、最大16種類）と
`X-Subset-Missing-Count`（重複を除いた総数）が付きます。`curl` では `-D -` でヘッダーを表示できます。
npm版とMakeの例はこのヘッダーを使うため、サーバーも警告対応版に更新してください。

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

## 検証と計測

```sh
npm test
npm run --silent benchmark > ../dist/worker/node-cpu.json
npm run --silent benchmark -- "$SUBSET_ORIGIN" > ../dist/worker/http.json
npm run --silent benchmark -- "$SUBSET_ORIGIN" --loads > ../dist/worker/loads.json
npm run --silent benchmark:long > ../dist/worker/long-node.json
npm run --silent benchmark:long -- "$SUBSET_ORIGIN" > ../dist/worker/long-http.json
```

- `benchmark` は引数なしではTTFをメモリに読み込んだ後の生成処理をNode.jsのスレッドCPU時間で計測します。小さな見本フォントを使ったWasm初期化は `setupMs` に分けて記録します。
- `benchmark` にオリジンを指定すると全16書体に4回ずつリクエストします。記録されるのは通信時間を含む経過時間と、返却時のRay IDです。
- `--loads` を付けると短文ごとに16書体を一巡し、読み込み済み書体の入れ替えを促します。実際に読み込んだかどうかは `X-Subset` で確認してください。
- `X-Subset` の `load` は元フォントを読んで生成、`generate` は読み込み済みの書体から生成、`hit` はWorkersのキャッシュからの応答です。書体の読み込みはランタイムの起動と別の処理です。
- `benchmark:long` は読み込み済みの各書体で11条件を比較します。Node.jsでは各10回、HTTPでは小型版と全収録版を読み込んだあと各1回です。HTTP版では長文とプリセットの動的生成を有効にしてください。テキストは比較用の短文も含めてPOSTし、プリセット単独はGETします。`maxRssKiB` はNode.jsプロセス全体のピークです。
- `X-Subset: preset` は事前生成済みTTFの直接配信です。動的生成の計測とは分けてください。
- [Workers FreeのCPU上限](https://developers.cloudflare.com/workers/platform/limits/#cpu-time)は1リクエスト10msです。散発的な超過は許容されることがあります。上限が適用されると、そのリクエストの実行が打ち切られ、エラー1102（`exceededCpu`）になります。後続のリクエストにも影響する[1日あたりのリクエスト数の制限](https://developers.cloudflare.com/workers/platform/limits/#requests)は別にあります。固定セットの配信には事前生成版を推奨します。
- `npx wrangler tail --format json` の `event.request.headers["cf-ray"]` とベンチマークの `ray` を照合し、`cpuTime` と `outcome` を確認できます。リアルタイムログは一部が省略されることがあります。
- [Workers Logs](https://developers.cloudflare.com/workers/observability/logs/workers-logs/) で対象のWorkerと実行時刻を指定し、`$metadata.rayId` と照合して `$workers.cpuTimeMs` と `$workers.outcome` を確認します。CPU時間は整数ミリ秒に切り捨てられるので、10msと表示された場合は境界値として扱います。[無料枠の上限](https://developers.cloudflare.com/workers/platform/limits/#cpu-time)は各リクエストに適用されます。
