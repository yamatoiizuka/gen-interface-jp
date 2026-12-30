import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { after, before, test } from "node:test";
import { setTimeout as delay } from "node:timers/promises";
import * as hb from "harfbuzzjs";
import { createTestHarness } from "wrangler";
import { subset } from "../src/node.js";
import { createSubsetter, sourcePath } from "../src/subset.js";

const server = createTestHarness({ workers: [{ configPath: "wrangler.jsonc" }] });
before(() => server.listen());
after(() => server.close());

const weights = ["Thin", "ExtraLight", "Light", "Regular", "Medium", "SemiBold", "Bold", "ExtraBold"];
const request = (path, text) => server.fetch(`${path}?text=${encodeURIComponent(text)}`);
const face = (bytes) => new hb.Face(new hb.Blob(bytes), 0);

test("both families and all eight weights return a real, small static TTF", async () => {
  const text = "日本語のOGP画像、𠮷+ Aか\u3099";
  for (const [family, prefix] of [["normal", "GenInterfaceJP"], ["display", "GenInterfaceJPDisplay"]]) {
    for (const [i, weight] of weights.entries()) {
      const number = (i + 1) * 100;
      const res = await request(`/${family}/${number}.ttf`, text);
      assert.equal(res.status, 200);
      assert.equal(res.headers.get("Content-Type"), "font/ttf");
      assert.equal(res.headers.get("Access-Control-Allow-Origin"), "*");
      assert.match(res.headers.get("Link"), /OFL.txt/);
      const data = await res.arrayBuffer();
      assert.ok(data.byteLength < 50_000);
      assert.deepEqual(new Uint8Array(data), await subset({ family, weight: number, text }));
      assert.equal(new DataView(data).getUint32(0), 0x00010000);
      const f = face(data);
      assert.equal(f.getName(6, "en"), `${prefix}-${weight}`);
      assert.match(f.getName(13, "en"), /Open Font License/);
      assert.deepEqual(f.getAxisInfos(), {});
      assert.deepEqual(new Set(f.collectUnicodes()), new Set([...(text + "が")].map(c => c.codePointAt(0))));
    }
  }
});

test("title fonts match full-font subsetting and never hide out-of-set characters", async () => {
  const wasm = new URL(import.meta.resolve("harfbuzzjs/dist/harfbuzz-subset.wasm"));
  const full = createSubsetter(await WebAssembly.compile(await readFile(wasm)));
  const mixed = ["日本語のOGP画像と文字組みの工夫", "「Office AV é」 は\u3099、ｶﾅ！", "は\u3099", "𠮷と弌", "カタカナ"];
  for (const family of ["normal", "display"]) {
    for (let weight = 100; weight <= 800; weight += 100) {
      const path = `/${family}/${weight}.ttf`;
      const read = () => readFile(`../dist/worker/assets/_fonts${path}`);
      for (const text of mixed) {
        const chars = new Set(text + text.normalize("NFC"));
        const { bytes } = await full(path, chars, read);
        const optimized = await subset({ family, weight, text });
        assert.deepEqual(optimized, bytes);
      }
    }
  }
  const path = "/normal/400.ttf";
  assert.equal(sourcePath(path, new Set("日本語のOGP画像")), "/_titles" + path);
  assert.equal(sourcePath(path, new Set("𠮷と弌")), "/_fonts" + path);
  assert.equal((await server.fetch("/_titles/normal/400.ttf")).status, 404);
});

function shape(f, text, features) {
  const font = new hb.Font(f);
  const buf = new hb.Buffer();
  buf.addText(text);
  buf.guessSegmentProperties();
  buf.setLanguage("ja");
  hb.shape(font, buf, features.map(tag => new hb.Feature(tag)));
  return buf.getGlyphInfosAndPositions().map(g => [
    g.cluster, g.xAdvance, g.yAdvance, g.xOffset, g.yOffset, font.glyphToPath(g.codepoint),
  ]);
}

test("default shaping and Japanese punctuation features match the source", async () => {
  const path = "/display/700.ttf";
  const source = face(await readFile(`../dist/worker/assets/_fonts${path}`));
  const lines = ["「日本語」、𠮷！は\u3099", "AV Office + fi"];
  const sub = face(await (await request(path, lines.join(""))).arrayBuffer());
  assert.ok(sub.getTableFeatureTags("GSUB").includes("ss09"));
  assert.ok(sub.getTableFeatureTags("GPOS").includes("halt"));
  for (const line of lines) {
    for (const features of [[], ["ss09"], ["halt"]]) {
      assert.deepEqual(shape(sub, line, features), shape(source, line, features));
    }
  }
});

test("cache keys ignore text order and duplicates, but keep family and weight", async () => {
  const path = "/normal/400.ttf";
  const first = await request(path, "花火と夏");
  const data = await first.arrayBuffer();
  assert.ok(["load", "generate"].includes(first.headers.get("x-subset")));
  // Cache writes run in waitUntil.
  let mode;
  for (let i = 0; i < 20 && mode !== "hit"; ++i) {
    await delay(10);
    const next = await request(path, "夏と花火夏");
    mode = next.headers.get("x-subset");
    assert.deepEqual(await next.arrayBuffer(), data);
  }
  assert.equal(mode, "hit");
  const fresh = await request(path, "秋の花火");
  assert.equal(fresh.headers.get("x-subset"), "generate");
  await fresh.arrayBuffer();
  const responses = await Promise.all([
    request("/display/400.ttf", "夏と花火"), request("/normal/700.ttf", "夏と花火"),
    request("/normal/700.ttf", "夏と花火🗼"),
  ]);
  for (const res of responses) assert.equal(res.status, 200);
  const [display, bold, mixed] = await Promise.all(responses.map(r => r.arrayBuffer()));
  assert.notDeepEqual(data, display);
  assert.notDeepEqual(data, bold);
  assert.deepEqual(bold, mixed);
});

test("cached font bytes never carry another request's missing characters", async () => {
  const path = "/display/500.ttf";
  const first = await request(path, "気温≒≒😊");
  assert.equal(first.status, 200);
  assert.equal(first.headers.get("X-Subset-Missing"), "U+2252,U+1F60A");
  assert.equal(first.headers.get("X-Subset-Missing-Count"), "2");
  assert.match(first.headers.get("Access-Control-Expose-Headers"), /X-Subset-Missing, X-Subset-Missing-Count/);
  const bytes = await first.arrayBuffer();
  let mode;
  for (let i = 0; i < 20 && mode !== "hit"; i++) {
    await delay(10);
    const clean = await request(path, "気温");
    mode = clean.headers.get("X-Subset");
    assert.equal(clean.headers.get("X-Subset-Missing"), null);
    assert.equal(clean.headers.get("X-Subset-Missing-Count"), null);
    assert.deepEqual(await clean.arrayBuffer(), bytes);
  }
  assert.equal(mode, "hit");
  const other = await request(path, "気温✔");
  assert.equal(other.headers.get("X-Subset"), "hit");
  assert.equal(other.headers.get("X-Subset-Missing"), "U+2714");
  assert.equal(other.headers.get("X-Subset-Missing-Count"), "1");
  assert.deepEqual(await other.arrayBuffer(), bytes);
});

test("invalid requests never expose a full font", async () => {
  const path = "/normal/400.ttf";
  for (const [url, status] of [
    ["/variable.ttf?text=test", 404], ["/normal/900.ttf?text=a", 404],
    ["/_fonts/normal/400.ttf", 404], [path, 400], [path + "?text=", 400],
    [path + "?text=a&text=b", 400], [path + "?text=🗼", 422],
    [path + "?text=" + "本".repeat(257), 413],
  ]) {
    const res = await server.fetch(url);
    assert.equal(res.status, status);
    assert.equal(res.headers.get("Cache-Control"), "no-store");
    assert.ok((await res.json()).error);
  }
  assert.equal((await server.fetch(path + "?preset=jis1")).status, 403);
  assert.equal((await server.fetch(path, { method: "POST" })).status, 405);
  assert.equal((await server.fetch(path, { method: "OPTIONS" })).status, 204);
  const head = await server.fetch(path + "?text=a", { method: "HEAD" });
  assert.equal(head.status, 200);
  assert.equal((await head.arrayBuffer()).byteLength, 0);
  const max = await request(path, "𠮷".repeat(256));
  assert.equal(max.status, 200);
  await max.arrayBuffer();
  assert.match(await (await server.fetch("/OFL.txt")).text(), /Gen Interface JP Project Authors/);
});
