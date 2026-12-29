# TTF subsets for Open Graph images, documents and embedded UIs

English | [日本語](README.ja.md)

Build a TTF from any of the 16 static Normal and Display faces. The API server
holds the source fonts and runs HarfBuzz. For a small font, send just the
`text` you need. For a Japanese UI, choose one `preset` and optionally add
characters with `text`.

| Preset | Coverage | Code points | Normal 400 |
| --- | --- | ---: | ---: |
| `jis1` | Kana, Latin, digits, symbols and the 2,965 JIS X 0208 level 1 kanji | 4,511 | 1,554,532 B |
| `jis2` | All of `jis1` plus the 3,390 level 2 kanji | 7,901 | 2,892,740 B |

These figures are for version 0.9.0. Both presets include hiragana, katakana,
halfwidth kana, Latin letters, ASCII and fullwidth digits, spaces and punctuation.
They also include ¥, ～, —, –, •, €, ©, ®, ™, «, », ¡, ¿ and non-breaking space (U+00A0).
The source font lacks ≒ (U+2252).

You can [check translation files offline](#check-translation-files-offline).
Use `check --preset jis1` for that preset, or `check --font device.ttf` for the
exact TTF you plan to ship. Both work without Python.

## Use an existing API

The npm `subset` client is **experimental**. There is no default public endpoint.
Set `SUBSET_ORIGIN` to the HTTP or HTTPS origin, without a path, query or fragment.
The examples use a local service. To run your own, start with [server setup](#server-setup).

### Get a device font from the command line

Run curl on a development machine or in CI. Ship the TTF and its license with the device.

```sh
export SUBSET_ORIGIN=http://127.0.0.1:8787
curl -fsS "$SUBSET_ORIGIN/normal/400.ttf?preset=jis1" -o device.ttf
curl -fsS "$SUBSET_ORIGIN/OFL.txt" -o OFL.txt
```

For a smaller font, put all fixed labels and any digits that can change in a
UTF-8 file. Use `@-` for stdin. This example requires POST support.

```sh
curl -fsS -H 'Content-Type: text/plain; charset=utf-8' --data-binary @labels.txt \
  "$SUBSET_ORIGIN/normal/400.ttf" -o labels.ttf
```

Copy the [Makefile example](examples/embedded.mk) or run it from the repository root.

```sh
make -f worker/examples/embedded.mk
make -f worker/examples/embedded.mk PRESET=jis2 OUTPUT=extended.ttf
make -f worker/examples/embedded.mk PRESET= INPUT=labels.txt OUTPUT=labels.ttf
```

The default is `jis1`. Pass `PRESET=` for the file alone. Set `FAMILY` and `WEIGHT` to
select the face. The recipe checks the response before replacing the previous
font. Save the result as a build input to avoid repeating the download.

### Call the API from npm

Install a version of `gen-interface-jp` that includes the `subset` client.
For this draft, pass the locally packed `.tgz` to `npm install`. Existing CSS
imports are unchanged.

```js
import { subset } from "gen-interface-jp";

const panel = await subset({ text: "温度：℃0123456789" });
const ui = await subset({ preset: "jis1" });
const custom = await subset({ preset: "jis2", text: "𠮷" });
const text = "日本語のOGP画像と文字組みの工夫";
const data = await subset({ family: "display", weight: 700, text });
```

The result is a TTF as a `Uint8Array`. In Node.js the client uses `SUBSET_ORIGIN`
by default. For browsers or to override the environment, pass an explicit origin,
for example `await subset({ origin: "http://127.0.0.1:8787", preset: "jis1" })`.

Projects using npm can also use the CLI against the same service.

```sh
npx gen-interface-jp subset --preset jis1 -o device.ttf
npx gen-interface-jp subset --preset jis2 --text "𠮷" -o custom.ttf
npx gen-interface-jp subset --input labels.txt -o labels.ttf
printf '温度23℃' | npx gen-interface-jp subset --input - -o temperature.ttf
```

The client automatically switches to POST above 256 code points. Short GETs
place text in the URL and use the Workers cache. POST bypasses the cache and
returns `private, no-store`. Long input stays in the body even if most characters
repeat. Use a trusted service or local generation for private text.

For repeated public labels, `text: [...new Set(labels)].join("\n")` removes
duplicate labels before sending them. Keeping each label intact preserves
combining sequences. This works with a GET-only Worker when the result fits
in 256 code points, including separators.

On HTTP failure, the client throws an error with numeric `status`. The message
includes the API's reason when available. The CLI leaves the existing file in
place if it receives an error, partial response or invalid TTF header.

### Missing characters

The generator automatically checks `text` against the source font using the same
rules as `check()`. With partial coverage, `subset()` returns the TTF and calls
`console.warn` once. The CLI reports the warning on stderr, saves the font and exits successfully.

```js
const data = await subset({ text: "温度≒23℃" });
// [gen-interface-jp] Missing characters in subset: "≒" (U+2252)
```

To handle missing characters yourself, pass `onMissing(missing, total)`.
The callback replaces the default warning and runs only for missing input.
An empty function suppresses the warning.

```js
const missing = [];
const font = await subset({
  text: "温度≒23℃",
  onMissing(chars, total) {
    missing.push(...chars);
  },
});
```

The HTTP callback and default warning show up to 16 distinct characters in
input order. `total` counts all distinct missing characters. The in-process
Node.js callback receives the full list.
CR, LF and tabs are ignored. Presets already contain only supported characters.
Use the [offline checker](#check-translation-files-offline) to fail CI on missing characters.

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
If you have a matching release ZIP, replace `make font` below with these
commands. Use the version in `pyproject.toml` and copy only the static faces.

```sh
version=0.9.0
unzip "GenInterfaceJP-$version.zip"
mkdir -p dist/ttf
cp -R "GenInterfaceJP-$version/Gen Interface JP" "GenInterfaceJP-$version/Gen Interface JP Display" dist/ttf/
```

Otherwise build all 16 faces locally.

```sh
uv sync --frozen --extra dev
make font
make worker-assets
cd worker
npm ci
```

Run the remaining commands in `worker/`. After rebuilding the fonts, run
`make worker-assets` again from the root.

The build also prepares a smaller source font covering the same 4,511 characters
as `jis1`. Up to 256 distinct characters use this source if every
character is covered. A title with 𠮷 or a level 2 kanji automatically uses
the full source. The API is the same in both cases.

## 1. Self-host

### Choose a preset, specify text, or combine them

The repository’s `./src/node.js` runs locally without an HTTP server.

```js
import { subset } from "./src/node.js";
import { writeFile } from "node:fs/promises";

const ui = await subset({ preset: "jis1" });
const extended = await subset({ preset: "jis2" });
const custom = await subset({ preset: "jis1", text: "𠮷" });
await writeFile("device.ttf", custom);
```

Here `custom` adds 𠮷 to the level 1 UI font. The result is a TTF as a
`Uint8Array`. The defaults are `family: "normal"` and `weight: 400`.
The font retains supported literal and NFC-composed forms. For example, は
followed by a combining dakuten also includes ば.

For a custom character set, concatenate the characters you need and pass
them as `text`. A temperature and humidity display could use the following.

```js
const labels = ["温度", "湿度", "：", "℃", "%"];
const digits = "0123456789";
const font = await subset({ text: labels.join("") + digits });
```

Direct generation keeps text in the process and has no HTTP input limit.
It runs on the calling thread. Bound concurrency for large workloads.

### Prebuild device fonts

`npm run presets` builds 32 TTFs across both presets and all 16 static faces
under `../dist/worker/presets/{jis1|jis2}/{normal|display}/{weight}.ttf`.
Ship the face you need with `../dist/worker/presets/OFL.txt`.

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
| `npm run deploy:presets` | Short GETs and prebuilt presets, including text already covered |
| `npm run deploy -- --var LONG_SUBSETS:true` | Short GETs, dynamic presets with optional extra text, and long POSTs |

The preset command builds 32 TTFs under `../dist/worker/assets/_presets/` before deployment.
For example, `?preset=jis1&text=温度` streams the same file as `?preset=jis1`.
Unsupported characters still appear in the diagnostic headers. Only supported
characters outside the preset, such as 𠮷, require dynamic generation.
Run `npm run deploy:presets -- --var LONG_SUBSETS:true` to also allow those
additions and long POSTs. Test long inputs locally with `npm run dev -- --var LONG_SUBSETS:true`.
Configure authentication and rate limiting at your ingress before exposing a
large-input service publicly.

Set `SUBSET_ORIGIN` to the origin printed at deployment. The Worker reads the
original TTFs through the Static Assets binding. No KV or R2 setup is needed.

## HTTP contract

`GET /{family}/{weight}.ttf?text=...` and `GET /{family}/{weight}.ttf?preset=jis1`
return `font/ttf`. The two parameters can be combined. The server also accepts
`HEAD` and `OPTIONS`. The license and copyright notices are at `/OFL.txt`.

| Parameter | Accepted values |
| --- | --- |
| family | `normal` or `display` |
| weight | 100, 200, 300, 400, 500, 600, 700, 800 |
| preset | Either `jis1` or `jis2` in the URL for GET or POST |
| text | GET accepts up to 256 Unicode code points including repetitions. POST accepts a UTF-8 body of up to 512 KiB |

Send long text as a raw `text/plain` body to `POST /{family}/{weight}.ttf`.
Save UI strings to a UTF-8 file named `labels.txt` for the second example.

```sh
curl -f 'http://127.0.0.1:8787/normal/400.ttf?preset=jis2' -o device.ttf
curl -f -H 'Content-Type: text/plain; charset=utf-8' --data-binary @labels.txt \
  'http://127.0.0.1:8787/normal/400.ttf?preset=jis1' -o labels.ttf
```

Supply at least one of `text` and `preset`. Unknown presets, duplicate parameters
and malformed UTF-8 bodies return 400. Unknown faces return 404, oversized input
413, invalid content types 415, and text with no supported characters and no preset 422.
Disabled dynamic presets return 403 and disabled POSTs return 405. Mixed input
retains supported characters. Provide a fallback for missing glyphs such as emoji.

Partial responses carry `X-Subset-Missing` (up to 16 distinct codes such as `U+2252,U+1F60A`)
and `X-Subset-Missing-Count` (the total distinct count). Use `curl -D -` to see them.
The npm client and Make example need a server that sends these headers.

## Check translation files offline

Extract `GenInterfaceJP-<version>-check.zip` for the same release as your fonts.
Keep its folder as `tools/gen-interface-jp` in your project. The checker runs on
Node.js 22.17+ (tested on 24) without npm or an API server.

```sh
node tools/gen-interface-jp/check.mjs locales/*.json labels.txt
```

For example, if `locales/ja.json` contains `{"status":{"temperature":"温度≒23℃"}}`,
the checker reports the following on stderr.

```text
locales/ja.json:$["status"]["temperature"]: missing "≒" (U+2252)
```

Run the command before your build in CI. It exits with `0` for complete coverage,
`1` for missing characters or `2` for invalid input such as unreadable files,
malformed UTF-8 or invalid JSON.

- For `.json` files, it checks string values, including nested objects and arrays, and skips keys.
- Other files are UTF-8 text with line numbers. Use `-` for stdin or `--format json -` for JSON on stdin.
- It compares literal Unicode code points, ignoring CR, LF and tabs. It does not test shaping or variation sequences.

By default, the checker uses the character set shared by the 16 static faces and
the variable font. **For embedded devices**, select the same preset as your
firmware, or check the actual TTF if you added or removed characters.

```sh
node tools/gen-interface-jp/check.mjs --preset jis1 "locales/*.json"
node tools/gen-interface-jp/check.mjs --font device.ttf "locales/*.json"
```

The preset check needs no font files. `--font` reads the Unicode cmap (format 4
or 12) directly from the TTF. Use one option per invocation. Quoted globs work
even when the shell leaves them unexpanded.

### Check through npm

With a version that includes this feature installed, use the CLI or the synchronous JavaScript API.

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

`missing` lists each missing character once in input order. `coverage` is the
fraction of covered code points, counting repetitions. Empty input returns `1`.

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
- `benchmark:long` compares 11 cases per face after warming both sources. It runs each
  case ten times locally or once per HTTP endpoint. Enable dynamic presets and
  POST for the HTTP run. Text cases use POST, including the short control.
  Preset-only cases use GET. `maxRssKiB` is peak RSS for the whole Node process.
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
