# OGP画像向けの動的TTFサブセット

[English](README.md) | 日本語

タイトルなど、描画する文字を渡すと、その文字に必要なグリフを収録したTTFが返ります。
NormalとDisplayの静的版、各8ウェイトに対応しています。
自分のNode.jsプロセス内で生成する方法と、HTTPで取得する方法があります。
このディレクトリは実験用です。公開済みのWebフォント用npmパッケージに変更はありません。

## 準備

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

## 1. 自分のサーバーで生成する

### Node.jsから直接呼ぶ

```js
import { subset } from "./src/node.js";

const text = "日本語のOGP画像と文字組みの工夫";
const data = await subset({ family: "display", weight: 700, text });
```

戻り値はTTFの `Uint8Array` です。入力文字列はサーバーの外に送られません。
`family` の既定値は `normal`、`weight` の既定値は `400` です。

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

ローカルで上記と同じHTTP APIを試せます。同じポートを使う場合はNode版を先に停止してください。

```sh
npm run build
npx wrangler login
npm run deploy
```

`build` はドライラン、`deploy` は設定したCloudflareアカウントへの公開です。
デプロイ時に表示されるオリジンを `SUBSET_ORIGIN` に指定します。
元フォントはWorkers Static Assetsから内部で読み込みます。KVとR2の準備は不要です。

```js
import { fetchSubset } from "./src/client.js";

const text = "日本語のOGP画像と文字組みの工夫";
const data = await fetchSubset(process.env.SUBSET_ORIGIN, {
  family: "display", weight: 700, text,
});
```

このクライアントはセルフホスト版でも使えます。HTTPでは文字列がURLに入るので、
非公開の文面にはローカル生成を推奨します。Workers Logsではクエリを非表示にしています。

### OGP生成で使う

上のいずれかの方法で得た `data` を `ImageResponse` の `fonts` に渡します。
同じ書体で描画する固定文や日付も `text` に含めてください。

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

## HTTP仕様

`GET /{family}/{weight}.ttf?text=...` で `font/ttf` を返します。
`HEAD` と `OPTIONS` にも対応します。配布用のライセンスは [OFL](https://openfontlicense.org/) で、
同じサーバーの `/OFL.txt` から取得できます。

| パラメータ | 値 |
| --- | --- |
| family | `normal` または `display` |
| weight | 100、200、300、400、500、600、700、800 |
| text | 1〜256 Unicodeコードポイント。重複を含めて数えます |

文字列は `URLSearchParams` などでエンコードしてください。空欄・重複パラメータは400、
未対応の書体は404、長すぎる入力は413、全文字が未収録の場合は422です。
一部が未収録の場合は収録文字だけを返します。絵文字などは描画側で別途フォールバックしてください。

## 検証と計測

```sh
npm test
npm run --silent benchmark > ../dist/worker/node-cpu.json
npm run --silent benchmark -- "$SUBSET_ORIGIN" > ../dist/worker/http.json
```

- 引数なしではTTFをメモリに読み込んだ後の生成処理をNode.jsのスレッドCPU時間で計測します。小さな見本フォントを使ったWasm初期化は `setupMs` に分けて記録します。
- オリジンを指定すると全16書体に4回ずつリクエストします。記録されるのは通信時間を含む経過時間と、返却時のRay IDです。
- `X-Subset` の `load` は元フォントを読んで生成、`generate` は読み込み済みの書体から生成、`hit` はWorkersのキャッシュからの応答です。書体の読み込みはランタイムの起動と別の処理です。
- [Workers Logs](https://developers.cloudflare.com/workers/observability/logs/workers-logs/) で対象のWorkerと実行時刻を指定し、`$metadata.rayId` と照合して `$workers.cpuTimeMs` と `$workers.outcome` を確認します。CPU時間は整数ミリ秒に切り捨てられるので、10msと表示された場合は境界値として扱います。[無料枠の上限](https://developers.cloudflare.com/workers/platform/limits/#cpu-time)は各リクエストに適用されます。
