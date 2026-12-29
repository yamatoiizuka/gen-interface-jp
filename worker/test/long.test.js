import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { after, before, test } from "node:test";
import { setTimeout as delay } from "node:timers/promises";
import * as hb from "harfbuzzjs";
import { createTestHarness } from "wrangler";
import fonts from "../../dist/worker/fonts.json" with { type: "json" };
import { subset } from "../src/node.js";
import { createService } from "../src/service.js";

const server = createTestHarness({
  workers: [{ configPath: "wrangler.jsonc", vars: { LONG_SUBSETS: "true" } }],
});
before(() => server.listen());
after(() => server.close());
const path = "/normal/400.ttf";
const post = (body, query = "", type = "text/plain; charset=UTF-8") =>
  server.fetch(path + query, { method: "POST", headers: { "Content-Type": type }, body });

function characters(bytes) {
  const face = new hb.Face(new hb.Blob(bytes), 0);
  return new Set(Array.from(face.collectUnicodes(), cp => String.fromCodePoint(cp)));
}

test("kana and latin work independently and both are covered by the cumulative JIS presets", () => {
  assert.deepEqual(Object.keys(fonts.presets).sort(), ["jis1", "jis2", "kana", "latin"]);
  const { kana, latin } = fonts.presets;
  assert.doesNotMatch(kana, /[\p{Script=Latin}\p{Unified_Ideograph}]/u);
  assert.doesNotMatch(latin, /[\p{Script=Hiragana}\p{Script=Katakana}\p{Unified_Ideograph}]/u);
  for (const ch of "あぱー゙パㇰｱﾞ「」。！？～") assert.ok(kana.includes(ch), ch);
  for (const ch of "AzéＡe\u0301—–•€©®™«»¡¿") assert.ok(latin.includes(ch), ch);
  const first = new Set(fonts.presets.jis1);
  const second = new Set(fonts.presets.jis2);
  assert.equal(first.size, 4511);
  assert.equal(second.size, first.size + 3390);
  for (const ch of kana + latin) assert.ok(first.has(ch), ch);
  for (const ch of first) assert.ok(second.has(ch));
  assert.ok(!first.has("弌"));
  assert.ok(second.has("弌"));
  for (const ch of "々亜漢字仝") assert.ok(first.has(ch), ch);
});

test("every preset produces the same TTF via text, local generation and Workers", async () => {
  for (const [preset, text] of Object.entries(fonts.presets)) {
    const direct = await subset({ preset });
    const chars = characters(direct);
    assert.deepEqual(chars, new Set(text));
    for (const ch of " 09０９¥%\u00a0") assert.ok(chars.has(ch), ch);
    for (const ch of "𠮷≒") assert.ok(!chars.has(ch), ch);
    assert.deepEqual(direct, await subset({ text }));
    const res = await server.fetch(path + "?preset=" + preset);
    assert.equal(res.status, 200);
    assert.deepEqual(new Uint8Array(await res.arrayBuffer()), direct);
  }
});

test("text adds just the requested characters to kana and latin", async () => {
  for (const [preset, text, extra] of [["kana", "A温度", "A温度"], ["latin", "は\u3099温度", "は\u3099ば温度"]]) {
    const res = await server.fetch(path + "?preset=" + preset + "&text=" + encodeURIComponent(text));
    assert.equal(res.status, 200);
    assert.deepEqual(characters(await res.arrayBuffer()), new Set(fonts.presets[preset] + extra));
  }
});

test("GET adds text to a preset and caches each preset independently", async () => {
  const expected = await subset({ preset: "jis1", text: "𠮷は\u3099" });
  const res = await server.fetch(path + "?preset=jis1&text=𠮷は\u3099");
  assert.deepEqual(new Uint8Array(await res.arrayBuffer()), expected);
  assert.ok(characters(expected).has("𠮷"));
  assert.ok(!characters(expected).has("弌"));
  let mode;
  for (let i = 0; i < 20 && mode !== "hit"; i++) {
    await delay(10);
    const next = await server.fetch(path + "?text=温度𠮷𠮷😊&preset=jis1");
    mode = next.headers.get("X-Subset");
    assert.equal(next.headers.get("X-Subset-Missing"), "U+1F60A");
    assert.deepEqual(new Uint8Array(await next.arrayBuffer()), expected);
  }
  assert.equal(mode, "hit");
  const other = await server.fetch(path + "?text=は\u3099𠮷&preset=jis2");
  assert.notEqual(other.headers.get("X-Subset"), "hit");
  assert.ok(characters(await other.arrayBuffer()).has("弌"));
});

test("long text can supplement a preset without using a shared cache", async () => {
  const text = "𠮷テスト".repeat(2500);
  const expected = await subset({ text: "テスト𠮷", preset: "jis1" });
  for (let i = 0; i < 2; i++) {
    const res = await post(text, "?preset=jis1");
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Cache-Control"), "private, no-store");
    assert.notEqual(res.headers.get("X-Subset"), "hit");
    assert.deepEqual(new Uint8Array(await res.arrayBuffer()), expected);
  }
  const options = await server.fetch(path, { method: "OPTIONS" });
  assert.match(options.headers.get("Access-Control-Allow-Methods"), /POST/);
});

test("POST with a preset reports distinct missing code points with bounded headers", async () => {
  const text = Array.from({ length: 300 }, (_, i) => String.fromCodePoint(0xf0000 + i)).join("");
  const res = await post(text.repeat(3) + "\r\n\t", "?preset=jis1");
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("X-Subset-Missing-Count"), "300");
  const codes = res.headers.get("X-Subset-Missing").split(",");
  assert.equal(codes.length, 16);
  assert.equal(codes[0], "U+F0000");
  assert.equal(codes[15], "U+F000F");
  assert.deepEqual(new Uint8Array(await res.arrayBuffer()), await subset({ preset: "jis1" }));
});

test("prebuilt mode serves all four presets and never drops extra text", async () => {
  const file = new URL(import.meta.resolve("harfbuzzjs/dist/harfbuzz-subset.wasm"));
  const service = createService(await WebAssembly.compile(await readFile(file)));
  const request = query => service.fetch(new Request("http://localhost" + path + query), {
    readPreset: async file => file,
  });
  for (const [name, text] of Object.entries({
    kana: "は\u3099なな～", latin: "Cafe\u0301 25%", jis1: "温度は\u3099～", jis2: "弌",
  })) {
    const res = await request("?preset=" + name);
    assert.equal(res.headers.get("X-Subset"), "preset");
    assert.equal(await res.text(), "/_presets/" + name + path);
    const covered = await request("?preset=" + name + "&text=" + encodeURIComponent(text));
    assert.equal(covered.headers.get("X-Subset"), "preset");
    assert.equal(covered.headers.get("X-Subset-Missing"), null);
    const missing = await request("?preset=" + name + "&text=" + encodeURIComponent(text + "≒"));
    assert.equal(missing.headers.get("X-Subset"), "preset");
    assert.equal(missing.headers.get("X-Subset-Missing"), "U+2252");
    assert.equal(await missing.text(), "/_presets/" + name + path);
    assert.equal((await request("?preset=" + name + "&text=𠮷")).status, 403);
  }
  const post = await service.fetch(new Request("http://localhost" + path + "?preset=jis1", {
    method: "POST", body: "温度≒".repeat(1000),
  }), { allowLarge: true, readPreset: async file => file });
  assert.equal(post.headers.get("X-Subset"), "preset");
  assert.equal(post.headers.get("Cache-Control"), "private, no-store");
  assert.equal(post.headers.get("X-Subset-Missing"), "U+2252");
  assert.equal(await post.text(), "/_presets/jis1" + path);
  assert.equal((await request("?preset=digits")).status, 400);
});

test("invalid presets, ambiguous requests, invalid UTF-8 and large bodies fail explicitly", async () => {
  for (const preset of ["", "constructor", "jis3", ["jis1"], 1, null, "digits"]) {
    await assert.rejects(subset({ preset, text: "本" }), { status: 400 });
  }
  for (const query of [
    "?preset=", "?preset=hiragana", "?preset=jis1,jis2", "?preset=jis1&preset=jis2",
    "?preset=jis1&bad=1", "?bad=1&text=本",
  ]) {
    assert.equal((await server.fetch(path + query)).status, 400);
  }
  assert.equal((await post("文", "?text=字")).status, 400);
  assert.equal((await post("文", "", "application/json")).status, 415);
  assert.equal((await post("文", "", "text/plain;charset=shift_jis")).status, 415);
  assert.equal((await post(new Uint8Array([0xe3, 0x81]))).status, 400);
  assert.equal((await post("")).status, 400);
  assert.equal((await post("あ".repeat(174763))).status, 413);
  const limit = await post("a".repeat(512 * 1024));
  assert.equal(limit.status, 200);
  assert.deepEqual(new Uint8Array(await limit.arrayBuffer()), await subset({ text: "a" }));
});
