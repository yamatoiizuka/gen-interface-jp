# OGP画像、長文、組み込み向けのTTFサブセット

[English](README.md) | 日本語

NormalとDisplayの静的版16書体から、必要なグリフを収録したTTFを作ります。
元フォントと生成処理はAPIサーバー側にあります。利用側は文字やセット名を送り、TTFを受け取ります。

| 用途 | 入力 | 生成する場所 |
| --- | --- | --- |
| OGP画像や固定ラベル | 描画する全文を `text` に指定 | Node.jsで直接生成、またはHTTPで取得 |
| 組み込み端末の基本フォント | `sets` に文字セットを列挙 | ビルド時に生成し、TTFを端末に同梱 |
| 製品名や人名に必要な文字を追加 | `sets` と `text` を併用 | 両方を合わせたTTFを1つ生成 |
| 投稿や文書ごとに異なる長文 | 本文を `text` に指定 | セルフホストで直接生成、またはPOST |

翻訳ファイルの[収録文字チェック](../README.ja.md#翻訳ファイルの収録文字チェック)はオフラインで実行できます。
組み込み用のTTFを生成した後に、そのファイルを対象に検査する手順もあります。

## APIを利用する

この試作版には共通の公開サーバーがありません。利用するAPIのオリジンを `SUBSET_ORIGIN` に指定してください。
以下はローカルの例です。サーバーを用意する場合は[生成側の準備](#生成側の準備)に進んでください。

### コマンドラインから組み込み用TTFを取得する

開発PCやCIに `curl` があれば実行できます。Node.jsやnpmのインストールは不要です。
6種類の文字セットを使う例です。端末には生成したTTFとライセンスを同梱します。

```sh
export SUBSET_ORIGIN=http://127.0.0.1:8787
curl -fsS "$SUBSET_ORIGIN/normal/400.ttf?sets=hiragana,katakana,latin,digits,symbols,jis1" \
  -o device.ttf
curl -fsS "$SUBSET_ORIGIN/OFL.txt" -o OFL.txt
```

表示する文言が決まっている場合は、UTF-8の `labels.txt` にまとめ、変動する数字だけを追加できます。
ファイルを標準入力から渡すときは `@-` を使います。この例にはPOST対応のサーバーが必要です。

```sh
curl -fsS -H 'Content-Type: text/plain; charset=utf-8' --data-binary @labels.txt \
  "$SUBSET_ORIGIN/normal/400.ttf?sets=digits" -o labels.ttf
```

ビルドに組み込む場合は[Makefileの例](examples/embedded.mk)をコピーして使えます。
リポジトリのルートから実行する場合は次のように指定します。

```sh
make -f worker/examples/embedded.mk
make -f worker/examples/embedded.mk INPUT=labels.txt SETS=digits OUTPUT=labels.ttf
```

`FAMILY` と `WEIGHT` で書体を選べます。本文だけを使う場合は `SETS=` を指定します。
取得したTTFを一時ファイルに保存し、正常な応答を確認してから置き換えます。
固定のフォントを使うなら、生成物をビルドの入力として保存しておけば、毎回の通信も省けます。

### npmから呼び出す

`subset` クライアントを含む版の `gen-interface-jp` をアプリにインストールします。
このPRを試す場合は、リリース用に作成したローカルの `.tgz` を `npm install` に渡します。
既存のCSSインポートも引き続き使えます。

```js
import { subset } from "gen-interface-jp";

const text = "日本語のOGP画像と文字組みの工夫";
const data = await subset({ family: "display", weight: 700, text });
```

戻り値はTTFの `Uint8Array` です。`origin` を直接指定する場合は、例えば
`await subset({ origin: "http://127.0.0.1:8787", sets: ["digits"], text: "残り時間" })`
と書きます。Node.jsでは省略時に `SUBSET_ORIGIN` を参照します。ブラウザでは `origin` を指定してください。

npmを使うプロジェクトでは、同じ接続先に対して次のコマンドも使えます。

```sh
npx gen-interface-jp subset --family display --weight 700 --text "日本語のOGP画像" -o title.ttf
npx gen-interface-jp subset --sets digits --input labels.txt -o labels.ttf
```

クライアントは256コードポイントを超えると自動的にPOSTします。短文GETはURLに文字列が入り、
Workersでキャッシュされます。POSTはキャッシュせず、応答に `private, no-store` を設定します。
非公開の文面には信頼できるサーバーか、後述のローカル生成を使ってください。

### 未収録文字の警告

`subset()` は生成時に `text` を元フォントの収録文字と照合します。別途 `check()` を呼ぶ必要はありません。
一部が未収録なら、収録されている文字でTTFを作り、1回だけ `console.warn` で通知します。
npmのCLIは標準エラーに警告を表示し、TTFを保存して正常終了します。

```js
const data = await subset({ text: "温度≒23℃" });
// [gen-interface-jp] Missing characters in subset: "≒" (U+2252)
```

同じ文字は一度だけ表示し、17種類以上なら先頭16種類と残りの数を表示します。
改行（CR、LF）とタブは無視します。文字セットは収録済みの文字で構成され、追加の `text` が検査対象です。
欠けた文字があればビルドを止めたい場合は[オフライン検査](../README.ja.md#翻訳ファイルの収録文字チェック)を使います。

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
`dist/ttf/` に同じバージョンの16書体があれば `make font` は省略できます。

```sh
uv sync --frozen --extra dev
make font
make worker-assets
cd worker
npm ci
```

以降は `worker/` で実行します。フォントを作り直したら、ルートで再度
`make worker-assets` を実行してください。

短い見出し向けに、下記の `jis1-ui` と同じ4,397字を収録した小型の元フォントも準備します。
必要な文字が重複を除いて256字以内で、すべてが小型版にあるときは、その書体から生成します。
「𠮷」や第2水準の漢字などを含むときは自動で全収録版を使います。指定方法は共通です。

## 1. 自分のサーバーで生成する

### テキスト、文字セット、または両方を指定する

ここではリポジトリ内の `./src/node.js` を使います。HTTPサーバーの起動は不要です。

```js
import { subset } from "./src/node.js";
import { writeFile } from "node:fs/promises";

const sets = ["hiragana", "katakana", "latin", "digits", "symbols", "jis1"];
const ui = await subset({ sets });
const label = await subset({ text: "温度 23℃" });
const custom = await subset({ sets, text: "𠮷" });
await writeFile("device.ttf", custom);
```

`text` には描画する文字列をそのまま渡します。`sets` の順序と重複は結果に影響しません。
例の `custom` は6セットに人名用の「𠮷」を追加します。返り値はTTFの `Uint8Array` です。
`family` は `normal`、`weight` は `400` が既定値です。
Node.jsでの直接生成にはHTTPの文字数・バイト数制限がなく、入力はプロセスの外に送られません。
大きな入力では生成中にスレッドを使うため、同時実行数の多いサービスではジョブキューなどで処理量を制御してください。

| `sets` の名前 | 対象 |
| --- | --- |
| `hiragana` | ひらがな、濁点・半濁点、長音符 |
| `katakana` | カタカナ、拡張・半角カナ、濁点・半濁点、長音符 |
| `latin` | ラテン文字（アクセント付き・全角を含む）、結合記号、半角スペース |
| `digits` | 半角・全角の0〜9 |
| `symbols` | ASCIIの記号と空白、JIS X 0208の1・2・8区、半角句読点、円記号 |
| `jis1` | JIS X 0208 第1水準の漢字2,965字 |
| `jis2` | 第2水準のみの漢字3,390字。両水準には `["jis1", "jis2"]` を指定 |

いずれも元フォントの収録範囲に限ります。`symbols` の対象のうち「≒」(U+2252) は未収録です。
指定した文字に加え、NFCで合成した文字も残します。例として「は」と結合濁点を続けて渡すと「ば」も収録されます。

### 組み込み向けに一括生成する

`npm run presets` で `../dist/worker/presets/{名前}/{normal|display}/{weight}.ttf` と
`../dist/worker/presets/OFL.txt` を生成します。使う書体とライセンスを取り出してください。

| 名前 | セット | 文字数 | Normal 400の例 |
| --- | --- | ---: | ---: |
| `jis1-kanji` | `jis1` | 2,965 | 1,084,284 B |
| `jis1-ui` | 上の例の6セット | 4,397 | 1,531,112 B |
| `jis12-kanji` | `jis1` と `jis2` | 6,355 | 2,415,320 B |

値はバージョン0.9.0での実測です。漢字だけの版には、かなや数字は含まれません。
画面の文言がすべて決まっていれば、文言を連結した `text` と変動する数字用の `sets: ["digits"]` などでさらに小さくできます。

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
| `npm run deploy:presets` | 短文GETと、一括生成の3パターンに一致する `sets` のGET |
| `npm run deploy -- --var LONG_SUBSETS:true` | 短文GET、任意の `sets` の組み合わせ、長文POST |

事前生成版はデプロイ前に48個のTTFを `../dist/worker/assets/_presets/` に生成します。文字セットだけを指定したときに、
その組み合わせと完全に一致するTTFを配信します。追加テキストがある場合は動的生成が必要です。
両方を有効にするには `npm run deploy:presets -- --var LONG_SUBSETS:true` を使います。
長文のローカル検証には `npm run dev -- --var LONG_SUBSETS:true` を使います。
外部に公開する場合は利用者の認証やレート制限を配備先で設定してください。

デプロイ時に表示されるオリジンを `SUBSET_ORIGIN` に指定します。
元フォントはWorkers Static Assetsから内部で読み込みます。KVとR2の準備は不要です。

## HTTP仕様

`GET /{family}/{weight}.ttf?text=...` または `GET /{family}/{weight}.ttf?sets=...` で `font/ttf` を返します。
両パラメータは併用できます。`HEAD` と `OPTIONS` にも対応します。配布用のライセンスは `/OFL.txt` にあります。

| パラメータ | 値 |
| --- | --- |
| family | `normal` または `display` |
| weight | 100、200、300、400、500、600、700、800 |
| sets | カンマ区切りのセット名。GETとPOSTで共通 |
| text | GETでは重複を含め最大256 Unicodeコードポイント。POSTでは本文にUTF-8で最大512 KiB |

長文は `POST /{family}/{weight}.ttf` に `text/plain` で送ります。本文はJSONやフォームに変換しません。
次の例では `labels.txt` に画面の文言をUTF-8で保存しておきます。

```sh
curl -f 'http://127.0.0.1:8787/normal/400.ttf?sets=hiragana,katakana,digits' -o kana.ttf
curl -f -H 'Content-Type: text/plain; charset=utf-8' --data-binary @labels.txt \
  'http://127.0.0.1:8787/normal/400.ttf?sets=digits' -o labels.ttf
```

`text` または `sets` の少なくとも一方を指定します。未知のセット、重複パラメータ、無効なUTF-8本文は400、
無効な書体は404、容量超過は413、POSTの形式違いは415、セットの指定がなく全文字が未収録なら422です。
無効化された動的セットは403、無効化されたPOSTは405です。一部が未収録の場合、収録文字だけを返します。
絵文字などは描画側でフォールバックしてください。

未収録文字があるTTFの応答には `X-Subset-Missing`（例 `U+2252,U+1F60A`、最大16種類）と
`X-Subset-Missing-Count`（重複を除いた総数）が付きます。`curl` では `-D -` でヘッダーを表示できます。
npm版とMakeの例はこのヘッダーを使うため、サーバーも警告対応版に更新してください。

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
- `benchmark:long` は読み込み済みの各書体で12条件を比較します。Node.jsでは各10回、HTTPでは小型版と全収録版を読み込んだあと各1回です。HTTP版では長文と任意セットを有効にしてください。テキストは比較用の短文も含めてPOSTし、文字セット単独はGETします。`maxRssKiB` はNode.jsプロセス全体のピークです。
- `X-Subset: preset` は事前生成済みTTFの直接配信です。動的生成の計測とは分けてください。
- [Workers FreeのCPU上限](https://developers.cloudflare.com/workers/platform/limits/#cpu-time)は1リクエスト10msです。散発的な超過は許容されることがあります。上限が適用されると、そのリクエストの実行が打ち切られ、エラー1102（`exceededCpu`）になります。後続のリクエストにも影響する[1日あたりのリクエスト数の制限](https://developers.cloudflare.com/workers/platform/limits/#requests)は別にあります。固定セットの配信には事前生成版を推奨します。
- `npx wrangler tail --format json` の `event.request.headers["cf-ray"]` とベンチマークの `ray` を照合し、`cpuTime` と `outcome` を確認できます。リアルタイムログは一部が省略されることがあります。
- [Workers Logs](https://developers.cloudflare.com/workers/observability/logs/workers-logs/) で対象のWorkerと実行時刻を指定し、`$metadata.rayId` と照合して `$workers.cpuTimeMs` と `$workers.outcome` を確認します。CPU時間は整数ミリ秒に切り捨てられるので、10msと表示された場合は境界値として扱います。[無料枠の上限](https://developers.cloudflare.com/workers/platform/limits/#cpu-time)は各リクエストに適用されます。
