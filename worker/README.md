# TTF subsets for Open Graph images, documents and embedded UIs

English | [日本語](README.ja.md)

Build a TTF from any of the 16 static Normal and Display faces. The API server
holds the source fonts and runs HarfBuzz. Clients send text or set names and receive a TTF.

| Use case | Selection | Where to generate |
| --- | --- | --- |
| Open Graph image or fixed label | Pass all visible `text` | Node.js or HTTP |
| Base font for an embedded device | List named `sets` | Build once and ship the TTF |
| Product names or additional kanji | Combine `sets` and `text` | One TTF covering both |
| User-generated documents | Supply the document as `text` | Self-host, directly or via POST |

You can [check translation files offline](../README.md#check-translation-files-offline).
For embedded builds, generate the checker from the exact TTF you plan to ship.

## Use an existing API

This draft has no default public endpoint. Set `SUBSET_ORIGIN` to your server's origin.
The examples use a local service. To run your own, start with [server setup](#server-setup).

### Get a device font from the command line

Run `curl` on a development machine or in CI. No Node.js or npm installation is needed.
This request combines six sets. Ship the TTF with the license.

```sh
export SUBSET_ORIGIN=http://127.0.0.1:8787
curl -fsS "$SUBSET_ORIGIN/normal/400.ttf?sets=hiragana,katakana,latin,digits,symbols,jis1" \
  -o device.ttf
curl -fsS "$SUBSET_ORIGIN/OFL.txt" -o OFL.txt
```

For fixed labels, save the UI strings to a UTF-8 file and include digits for changing values.
Use `@-` for standard input. This example requires POST support.

```sh
curl -fsS -H 'Content-Type: text/plain; charset=utf-8' --data-binary @labels.txt \
  "$SUBSET_ORIGIN/normal/400.ttf?sets=digits" -o labels.ttf
```

Copy the [Makefile example](examples/embedded.mk) into your build or run it from the repository root.

```sh
make -f worker/examples/embedded.mk
make -f worker/examples/embedded.mk INPUT=labels.txt SETS=digits OUTPUT=labels.ttf
```

Select the face with `FAMILY` and `WEIGHT`. Set `SETS=` to use only the input file.
The recipe checks the response before replacing the previous font. Save fixed
fonts as build inputs to avoid contacting the service on every build.

### Call the API from npm

Install a version of `gen-interface-jp` that includes the `subset` client.
For this draft, pass the locally packed `.tgz` to `npm install`. Existing CSS
imports are unchanged.

```js
import { subset } from "gen-interface-jp";

const text = "日本語のOGP画像と文字組みの工夫";
const data = await subset({ family: "display", weight: 700, text });
```

The result is a TTF as a `Uint8Array`. In Node.js the client uses `SUBSET_ORIGIN`
by default. For browsers or to override the environment, pass an explicit origin,
for example `await subset({ origin: "http://127.0.0.1:8787", sets: ["digits"], text: "残り時間" })`.

Projects using npm can also use the CLI against the same service.

```sh
npx gen-interface-jp subset --family display --weight 700 --text "日本語のOGP画像" -o title.ttf
npx gen-interface-jp subset --sets digits --input labels.txt -o labels.ttf
```

The client automatically switches to POST above 256 code points. Short GETs
place text in the URL and use the Workers cache. POST bypasses the cache and
returns `private, no-store`. Use a trusted service or local generation for private text.

### Missing characters

The generator automatically checks `text` against the source font using the same
rules as `check()`. With partial coverage, `subset()` returns the TTF and calls
`console.warn` once. The CLI reports the warning on stderr, saves the font and exits successfully.

```js
const data = await subset({ text: "温度≒23℃" });
// [gen-interface-jp] Missing characters in subset: "≒" (U+2252)
```

The warning lists the first 16 distinct missing characters and counts any others.
CR, LF and tabs are ignored. Named sets already contain only supported characters.
Use the [offline checker](../README.md#check-translation-files-offline) to fail CI on missing characters.

### Render an Open Graph image

Use the HTTP example's `data` or call `await subset({ family: "display", weight: 700, text })`
in a Next.js image handler. Include any extra labels or dates rendered with that face.
For blog posts, generating and storing the image at publication time avoids
loading the source font or regenerating the image on a reader's first visit.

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

## Server setup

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

The build also prepares a smaller source font covering the same 4,397 characters
as `jis1-ui` below. Up to 256 distinct characters use this source if every
character is covered. A title with 𠮷 or a level 2 kanji automatically uses
the full source. The API is the same in both cases.

## 1. Self-host

### Select text, named sets, or both

The repository’s `./src/node.js` runs locally without an HTTP server.

```js
import { subset } from "./src/node.js";
import { writeFile } from "node:fs/promises";

const sets = ["hiragana", "katakana", "latin", "digits", "symbols", "jis1"];
const ui = await subset({ sets });
const label = await subset({ text: "温度 23℃" });
const custom = await subset({ sets, text: "𠮷" });
await writeFile("device.ttf", custom);
```

`text` accepts a literal string. The order and repetition of names in `sets` do
not change the result. Here `custom` adds the name character 𠮷 to the six
selected sets. The result is a `Uint8Array`. The defaults are `family: "normal"`
and `weight: 400`. Direct calls keep text in the process and have no HTTP size
limit. Generation uses the calling thread. Bound concurrency or use a job queue
for large workloads.

| Set | Coverage |
| --- | --- |
| `hiragana` | Hiragana, voicing marks and prolonged sound mark |
| `katakana` | Katakana, phonetic extensions, halfwidth kana, voicing marks and prolonged sound mark |
| `latin` | Latin letters including accented and fullwidth forms, combining marks and ASCII space |
| `digits` | ASCII and fullwidth digits 0–9 |
| `symbols` | ASCII punctuation and space, JIS X 0208 rows 1, 2 and 8, halfwidth punctuation and yen |
| `jis1` | All 2,965 JIS X 0208 level 1 kanji |
| `jis2` | Only the 3,390 level 2 kanji. Use `["jis1", "jis2"]` for both levels |

Only supported characters are included. The source font lacks ≒ (U+2252) in
the symbols selection. The subset retains both literal and NFC-composed forms.
For example, は followed by combining dakuten also includes ば.

### Prebuild device fonts

`npm run presets` writes `../dist/worker/presets/{name}/{normal|display}/{weight}.ttf`
and `../dist/worker/presets/OFL.txt`. Ship the face you need with the license.

| Name | Selection | Characters | Normal 400 |
| --- | --- | ---: | ---: |
| `jis1-kanji` | `jis1` | 2,965 | 1,084,284 B |
| `jis1-ui` | The six sets above | 4,397 | 1,531,112 B |
| `jis12-kanji` | `jis1` and `jis2` | 6,355 | 2,415,320 B |

These sizes are for version 0.9.0. The kanji-only selections omit kana and
digits. For a smaller font, concatenate all fixed UI strings into `text` and
include `sets: ["digits"]` for changing values.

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

Test short GETs locally. Stop the Node server first if using the same port.

```sh
npm run build
npx wrangler login
```

`build` runs a dry run. Choose one deployment mode.

| Command | Accepted requests |
| --- | --- |
| `npm run deploy` | Short GETs |
| `npm run deploy:presets` | Short GETs and GETs matching one of the three prebuilt combinations |
| `npm run deploy -- --var LONG_SUBSETS:true` | Short GETs, arbitrary combinations of named sets, and long POSTs |

The preset command builds 48 TTFs under `../dist/worker/assets/_presets/` before deployment.
Only exact set selections without extra text use these assets. Run
`npm run deploy:presets -- --var LONG_SUBSETS:true` to also allow dynamic
combinations. Test long inputs locally with `npm run dev -- --var LONG_SUBSETS:true`.
Configure authentication and rate limiting at your ingress before exposing a
large-input service publicly.

Set `SUBSET_ORIGIN` to the origin printed at deployment. The Worker reads the
original TTFs through the Static Assets binding. No KV or R2 setup is needed.

## HTTP contract

`GET /{family}/{weight}.ttf?text=...` and `GET /{family}/{weight}.ttf?sets=...`
return `font/ttf`. The two parameters can be combined. The server also accepts
`HEAD` and `OPTIONS`. The license and copyright notices are at `/OFL.txt`.

| Parameter | Accepted values |
| --- | --- |
| family | `normal` or `display` |
| weight | 100, 200, 300, 400, 500, 600, 700, 800 |
| sets | Comma-separated set names in the URL for GET or POST |
| text | GET accepts up to 256 Unicode code points including repetitions. POST accepts a UTF-8 body of up to 512 KiB |

Send long text as a raw `text/plain` body to `POST /{family}/{weight}.ttf`.
Save UI strings to a UTF-8 file named `labels.txt` for the second example.

```sh
curl -f 'http://127.0.0.1:8787/normal/400.ttf?sets=hiragana,katakana,digits' -o kana.ttf
curl -f -H 'Content-Type: text/plain; charset=utf-8' --data-binary @labels.txt \
  'http://127.0.0.1:8787/normal/400.ttf?sets=digits' -o labels.ttf
```

Supply at least one of `text` and `sets`. Unknown sets, duplicate parameters
and malformed UTF-8 bodies return 400. Unknown faces return 404, oversized input
413, invalid content types 415, and text with no supported characters and no sets 422.
Disabled dynamic sets return 403 and disabled POSTs return 405. Mixed input
retains supported characters. Provide a fallback for missing glyphs such as emoji.

Partial responses carry `X-Subset-Missing` (up to 16 distinct codes such as `U+2252,U+1F60A`)
and `X-Subset-Missing-Count` (the total distinct count). Use `curl -D -` to see them.
The npm client and Make example need a server that sends these headers.

## Tests and timing

```sh
npm test
npm run --silent benchmark > ../dist/worker/node-cpu.json
npm run --silent benchmark -- "$SUBSET_ORIGIN" > ../dist/worker/http.json
npm run --silent benchmark -- "$SUBSET_ORIGIN" --loads > ../dist/worker/loads.json
npm run --silent benchmark:long > ../dist/worker/long-node.json
npm run --silent benchmark:long -- "$SUBSET_ORIGIN" > ../dist/worker/long-http.json
```

- With no argument, `benchmark` measures Node.js thread CPU time for subsetting
  after the TTF has been read into memory. `setupMs` reports Wasm setup, including
  a one-time subset of a small sample font.
- With an origin, `benchmark` makes four requests per face. The JSON records HTTP elapsed
  time including network latency, alongside the returned Ray ID when available.
- `--loads` cycles through the 16 faces for each title to exercise source reads.
  Check the observed `X-Subset` value for each request.
- The `X-Subset` header distinguishes a source font read (`load`), generation
  from a resident font (`generate`) and a Workers Cache API response (`hit`).
  A source read can occur in an already running isolate.
- `benchmark:long` compares 12 cases per face after warming both sources. It runs each
  case ten times locally or once per HTTP endpoint. Enable dynamic sets and
  POST for the HTTP run. Text cases use POST, including the short control.
  Set-only cases use GET. `maxRssKiB` is peak RSS for the whole Node process.
- `X-Subset: preset` streams a prebuilt TTF. Separate it from generated samples.
- [Workers Free](https://developers.cloudflare.com/workers/platform/limits/#cpu-time)
  allows 10 ms of CPU per request. Occasional overruns can succeed. Repeated
  overruns can terminate the affected invocation with error 1102 (`exceededCpu`).
  The [daily request cap](https://developers.cloudflare.com/workers/platform/limits/#requests)
  applies separately. Prebuild fixed selections.
- With `npx wrangler tail --format json`, match `event.request.headers["cf-ray"]`
  to the recorded `ray` and inspect `cpuTime` and `outcome`. Live logs can be sampled.
- In [Workers Logs](https://developers.cloudflare.com/workers/observability/logs/workers-logs/),
  select the Worker and time range, match `$metadata.rayId`, then inspect
  `$workers.cpuTimeMs` and `$workers.outcome`. Logs round down to whole
  milliseconds, so treat a reported 10 ms as borderline. The
  [Free CPU limit](https://developers.cloudflare.com/workers/platform/limits/#cpu-time)
  applies per invocation.
