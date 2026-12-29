# Dynamic TTF subsets for Open Graph images

English | [日本語](README.ja.md)

Generate a TTF containing the glyphs needed for a short title. The experimental
API supports all eight static weights of Normal and Display. It runs inside a
Node.js process or behind an HTTP endpoint. The published web font npm package
is unchanged.

## Setup

From the repository root, use the project's pinned Python and Node.js versions.
Skip `make font` if all 16 matching TTFs are already in `dist/ttf/`.

```sh
uv sync --frozen --extra dev
make font
make worker-assets
cd worker
npm ci
```

Run the remaining commands in `worker/`. After rebuilding the fonts, run
`make worker-assets` again from the root.

## 1. Self-host

### Generate a TTF directly in Node.js

```js
import { subset } from "./src/node.js";

const text = "日本語のOGP画像と文字組みの工夫";
const data = await subset({ family: "display", weight: 700, text });
```

The result is a `Uint8Array`. The text stays in your process. The defaults are
`family: "normal"` and `weight: 400`.

### Run an HTTP server

```sh
npm start
# In a second terminal
curl -fG http://127.0.0.1:8787/display/700.ttf \
  --data-urlencode 'text=日本語のOGP画像' -o title.ttf
```

The server listens on loopback by default. Configure `HOST` and `PORT` to change
the address. To integrate with a Fetch-compatible server, import
`handleRequest(request)` from `./src/node.js`. Keep `worker/` and `dist/worker/`
in their original relative locations when deploying.

## 2. Use Cloudflare Workers

```sh
npm run dev
```

Test the same HTTP API locally. Stop the Node server first if using the same port.

```sh
npm run build
npx wrangler login
npm run deploy
```

`build` runs a dry run. `deploy` publishes to the selected Cloudflare account.
Set `SUBSET_ORIGIN` to the origin printed at deployment. The Worker reads the
original TTFs through the Static Assets binding. No KV or R2 setup is needed.

```js
import { fetchSubset } from "./src/client.js";

const text = "日本語のOGP画像と文字組みの工夫";
const data = await fetchSubset(process.env.SUBSET_ORIGIN, {
  family: "display", weight: 700, text,
});
```

The client also works with the self-hosted HTTP endpoint. The URL contains the
text. Use local generation for private titles. Workers Logs is configured to
redact the query string.

### Render an Open Graph image

In a Next.js image handler, use the `data` from either example above. Include
any extra labels or dates rendered with that face in the request.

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

## HTTP contract

`GET /{family}/{weight}.ttf?text=...` returns `font/ttf`. The server also accepts
`HEAD` and `OPTIONS`. The font license and copyright notices are at `/OFL.txt`.

| Parameter | Accepted values |
| --- | --- |
| family | `normal` or `display` |
| weight | 100, 200, 300, 400, 500, 600, 700, 800 |
| text | 1–256 Unicode code points, including repetitions |

Encode the query with `URLSearchParams`. Missing, empty or extra parameters
return 400. Unknown faces return 404. Oversized input returns 413. A request
with no supported characters returns 422. For mixed input the subset covers
the supported characters. Provide a fallback for missing glyphs such as emoji.

## Tests and timing

```sh
npm test
npm run --silent benchmark > ../dist/worker/node-cpu.json
npm run --silent benchmark -- "$SUBSET_ORIGIN" > ../dist/worker/http.json
```

- With no argument, the benchmark measures Node.js thread CPU time for subsetting
  after the TTF has been read into memory. `setupMs` reports Wasm setup, including
  a one-time subset of a small sample font.
- With an origin, it makes four requests per face. The JSON records HTTP elapsed
  time including network latency, alongside the returned Ray ID when available.
- The `X-Subset` header distinguishes a source font read (`load`), generation
  from a resident font (`generate`) and a Workers Cache API response (`hit`).
  A source read can occur in an already running isolate.
- In [Workers Logs](https://developers.cloudflare.com/workers/observability/logs/workers-logs/),
  select the Worker and time range, match `$metadata.rayId`, then inspect
  `$workers.cpuTimeMs` and `$workers.outcome`. Logs round down to whole
  milliseconds, so treat a reported 10 ms as borderline. The
  [Free CPU limit](https://developers.cloudflare.com/workers/platform/limits/#cpu-time)
  applies per invocation.
