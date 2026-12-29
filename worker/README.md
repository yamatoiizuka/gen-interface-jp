# TTF subsets and character checks

English | [日本語](README.ja.md)

Two tools for Open Graph images and embedded devices.

- **TTF subsets**: build a TTF with just the characters you need from the 16 static Normal and Display faces.
- **Character checks**: find characters the font lacks in translation files and labels, offline.

Subsetting has no public server. Clone this repository and run it yourself.
The character check alone needs neither a clone nor a server.

1. [Choose characters](#choose-characters)
2. [Setup](#setup)
3. [Generate](#generate) (Node.js, HTTP server, Cloudflare Workers)
4. [Fetch from a server](#fetch-from-a-server) (curl, npm, Open Graph images)
5. [Character checks](#character-checks)
6. [HTTP contract](#http-contract)
7. [Tests and timing](#tests-and-timing)

## Choose characters

Pass the characters you need in `text`, or choose one `preset`. With both, `text` adds characters to the preset.
For the smallest file, use `text` alone.

| `preset` | Coverage | Code points | Normal 400 |
| --- | --- | ---: | ---: |
| `jis1` | Kana, Latin, digits, symbols and the 2,965 JIS X 0208 level 1 kanji | 4,511 | 1,554,532 B |
| `jis2` | All of `jis1` plus the 3,390 level 2 kanji | 7,901 | 2,892,740 B |

- These figures are for version 0.9.0.
- Both presets include hiragana, katakana, halfwidth kana, Latin letters, ASCII and fullwidth digits,
  spaces, punctuation, `¥ ～ — – • € © ® ™ « » ¡ ¿` and non-breaking space (U+00A0).
- Select a face with `family` (`normal` or `display`) and `weight` (100 to 800). The default is `normal` at 400.
- Combining sequences keep both the original characters and their NFC form. は followed by a combining
  dakuten also keeps ば.

## Setup

Place the 16 static faces in `dist/ttf/`. If you have the release ZIP for the same version, extract it
at the repository root. Match `version` to `pyproject.toml`.

```sh
version=0.9.0
unzip "GenInterfaceJP-$version.zip"
mkdir -p dist/ttf
cp -R "GenInterfaceJP-$version/Gen Interface JP" "GenInterfaceJP-$version/Gen Interface JP Display" dist/ttf/
```

Then stage the files for the generator.

```sh
uv sync --frozen --extra dev
make font            # skip if you placed the faces from the release ZIP
make worker-assets
cd worker
npm ci
```

Run the remaining commands in `worker/`. After rebuilding the fonts, run `make worker-assets` at the root again.

## Generate

| Method | Use it for |
| --- | --- |
| [Generate in Node.js](#generate-in-nodejs) | Build scripts, private text, device fonts in bulk |
| [Run an HTTP server](#run-an-http-server) | Fetching with `curl` or npm from your machine or CI |
| [Deploy to Cloudflare Workers](#deploy-to-cloudflare-workers) | Fetching on demand from an app, such as Open Graph images |

### Generate in Node.js

No server is needed. The result is a TTF as a `Uint8Array`.

```js
import { subset } from "./src/node.js";
import { writeFile } from "node:fs/promises";

const ui = await subset({ preset: "jis1" });
const custom = await subset({ preset: "jis1", text: "𠮷" });
const panel = await subset({ text: ["温度", "湿度", "：", "℃", "%"].join("") + "0123456789" });
await writeFile("device.ttf", custom);
```

- There is no input limit, and the text never leaves the process.
- Generation runs on the calling thread. Limit concurrency when you process large inputs in parallel.
- `npm run presets` writes 32 TTFs (2 presets × 16 faces) to
  `../dist/worker/presets/{jis1|jis2}/{normal|display}/{weight}.ttf`.
  Ship the TTFs you use together with `../dist/worker/presets/OFL.txt`.

### Run an HTTP server

```sh
npm start
# In another terminal
curl -fG http://127.0.0.1:8787/display/700.ttf --data-urlencode 'text=日本語のOGP画像' -o title.ttf
```

- The server binds to loopback by default. Change it with `HOST` and `PORT`.
- To add it to an existing server, use `handleRequest(request)` from `./src/node.js`.
- Keep `worker/` and `dist/worker/` in the same relative locations when you deploy.

### Deploy to Cloudflare Workers

```sh
npm run dev            # try short GET requests locally
npm run build          # dry run
npx wrangler login
```

Choose one deploy command for the requests you want to accept.

| Command | Accepted requests |
| --- | --- |
| `npm run deploy` | Short GET |
| `npm run deploy:presets` | Short GET, and GET for a preset with no added characters |
| `npm run deploy -- --var LONG_SUBSETS:true` | Short GET, dynamic presets with added characters, long POST |
| `npm run deploy:presets -- --var LONG_SUBSETS:true` | All of the above |

- `deploy:presets` builds 32 TTFs into `../dist/worker/assets/_presets/` before deploying.
  When `text` holds just characters from the preset, as in `?preset=jis1&text=温度`, the response is the
  same TTF as `?preset=jis1`.
- Adding a character that the source font has and the preset lacks, such as 𠮷, requires `LONG_SUBSETS`.
- To try long text locally, use `npm run dev -- --var LONG_SUBSETS:true`.
- The source fonts load from Workers Static Assets. You do not need KV or R2.
- For a public deployment, configure authentication or rate limiting on the platform.

## Fetch from a server

Set `SUBSET_ORIGIN` to the origin of the server you started or deployed.
Do not include a path, query or fragment.

```sh
export SUBSET_ORIGIN=http://127.0.0.1:8787
```

### curl and Make

```sh
curl -fsS "$SUBSET_ORIGIN/normal/400.ttf?preset=jis1" -o device.ttf
curl -fsS "$SUBSET_ORIGIN/OFL.txt" -o OFL.txt
```

When the screen text is fixed, save it with any changing digits as UTF-8 in `labels.txt` and generate from
those characters alone. Use `@-` for stdin. The server must accept POST.

```sh
curl -fsS -H 'Content-Type: text/plain; charset=utf-8' --data-binary @labels.txt \
  "$SUBSET_ORIGIN/normal/400.ttf" -o labels.ttf
```

For a build step, use the [Makefile example](examples/embedded.mk) from the repository root.
Set `PRESET` (default `jis1`), `INPUT`, `OUTPUT`, `FAMILY` and `WEIGHT`.

```sh
make -f worker/examples/embedded.mk PRESET=jis2 OUTPUT=extended.ttf
```

### npm

The npm `subset()` is an **experimental** client for this server.
The package does not generate TTFs by itself.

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

- You can also pass `origin`. Node.js falls back to `SUBSET_ORIGIN`. Browsers require `origin`.
- Up to 256 code points go by GET, and longer text goes by POST. GET puts the text in the URL and Workers
  caches the response. For private text, use a server you trust or [generate in Node.js](#generate-in-nodejs).
- On HTTP errors, `error.status` holds the status and `error.message` includes the server's reason.
  On errors and invalid responses, the CLI keeps the existing output file.

### Missing characters

`subset()` compares `text` with the source font. For partial coverage, it builds a TTF from the available
characters and warns once. The CLI writes the warning to stderr, saves the TTF and exits successfully.
Pass `onMissing(missing, total)` to receive one call instead of the warning.

```js
const missing = [];
const font = await subset({ text: "温度≒23℃", onMissing: chars => missing.push(...chars) });
// missing is ["≒"]
```

- Over HTTP, the callback receives the first 16 distinct characters in input order and the distinct count
  `total`. Direct generation passes every character.
- To fail a build on missing characters, use the [character checks](#character-checks).

### Use it for Open Graph images

Pass the result of `subset()` to `fonts` in `ImageResponse`. Include any fixed text or dates drawn in the
same face in `text`. Generating and storing the image at publish time avoids generation on view.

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

## Character checks

Extract `GenInterfaceJP-<version>-check.zip` for the same release as your fonts and keep its folder as
`tools/gen-interface-jp` in your project. The checker runs on Node.js 22.17+ (tested on 24) without npm
or a server.

```sh
node tools/gen-interface-jp/check.mjs locales/*.json labels.txt
```

Missing characters go to stderr. If `locales/ja.json` contains `{"status":{"temperature":"温度≒23℃"}}`,
the checker reports the following.

```text
locales/ja.json:$["status"]["temperature"]: missing "≒" (U+2252)
```

Run it before your build in CI. It exits with `0` for complete coverage, `1` for missing characters or
`2` for invalid input such as unreadable files, malformed UTF-8 or invalid JSON.

- For `.json` files, it checks string values, including nested objects and arrays, and skips keys.
  Other files are checked line by line as UTF-8 text.
- Use `-` for stdin, or `--format json -` for JSON on stdin.
- It compares literal code points, ignoring CR, LF and tabs. It does not test shaping or variation sequences.

### Check a device font

By default, the checker uses the character set shared by the 16 static faces and the variable font.
For a reduced font, select the same preset as your firmware or the actual TTF. Use one option per invocation.

```sh
node tools/gen-interface-jp/check.mjs --preset jis1 "locales/*.json"
node tools/gen-interface-jp/check.mjs --font device.ttf "locales/*.json"
```

`--preset` needs no font files. `--font` reads the Unicode cmap (format 4 or 12) directly from the TTF.

### Check through npm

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

`missing` lists each missing character once in input order. `coverage` is the fraction of covered code
points, counting repetitions. Empty input returns `1`.

## HTTP contract

```text
GET  /{family}/{weight}.ttf?text=...&preset=...
POST /{family}/{weight}.ttf?preset=...      body is UTF-8 text/plain
GET  /OFL.txt
```

Provide at least one of `text` and `preset`. The response is `font/ttf`. `HEAD` and `OPTIONS` also work.

| Parameter | Value |
| --- | --- |
| `family` | `normal` or `display` |
| `weight` | 100, 200, 300, 400, 500, 600, 700 or 800 |
| `preset` | One of `jis1` or `jis2` |
| `text` | Up to 256 code points for GET, counting repetitions. Up to 512 KiB in the body for POST |

Send the POST body as is, without JSON or form encoding.

| Status | Cause |
| --- | --- |
| 400 | Unknown preset, repeated parameter or invalid UTF-8 body |
| 403 | Dynamic preset generation is disabled |
| 404 | Invalid face |
| 405 | POST is disabled |
| 413 | Input too large |
| 415 | Wrong POST content type |
| 422 | No preset, and the font lacks every character |

For partial coverage, the response holds the available characters. Let your renderer fall back for emoji
and other missing characters.

| Response header | Content |
| --- | --- |
| `X-Subset-Missing` | Missing characters, up to 16, such as `U+2252,U+1F60A` |
| `X-Subset-Missing-Count` | Number of distinct missing characters |
| `X-Subset` | `load` read the source font and generated, `generate` used a loaded face, `hit` came from the cache, `preset` served a prebuilt TTF |
| `X-Font-Version` | Version of the source font |

With `curl`, show headers with `-D -`.

## Tests and timing

```sh
npm test
npm run --silent benchmark > ../dist/worker/node-cpu.json
npm run --silent benchmark -- "$SUBSET_ORIGIN" > ../dist/worker/http.json
npm run --silent benchmark -- "$SUBSET_ORIGIN" --loads > ../dist/worker/loads.json
npm run --silent benchmark:long > ../dist/worker/long-node.json
npm run --silent benchmark:long -- "$SUBSET_ORIGIN" > ../dist/worker/long-http.json
```

- Without arguments, `benchmark` measures generation after the TTF is in memory as Node.js thread CPU time.
  With an origin, it sends four requests to each of the 16 faces and records elapsed time including the
  network, and the Ray ID. `--loads` cycles through the faces to force loaded faces to change.
- `benchmark:long` compares 11 cases. With an origin, enable `LONG_SUBSETS` on the server.
- Check `X-Subset` to see whether a face was loaded. Keep `preset` apart from dynamic generation timings.
- The [Workers Free CPU limit](https://developers.cloudflare.com/workers/platform/limits/#cpu-time) is 10 ms
  per request. Past the limit, the request is terminated with error 1102 (`exceededCpu`). Use prebuilt
  presets to serve fixed sets.
- To read Workers CPU time, match the benchmark's `ray` to `event.request.headers["cf-ray"]` from
  `npx wrangler tail --format json` or to `$metadata.rayId` in
  [Workers Logs](https://developers.cloudflare.com/workers/observability/logs/workers-logs/). Workers Logs
  rounds down to whole milliseconds, so treat a reported 10 ms as borderline.
