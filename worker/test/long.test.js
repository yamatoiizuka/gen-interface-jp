import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { after, before, test } from "node:test";
import { setTimeout as delay } from "node:timers/promises";
import * as hb from "harfbuzzjs";
import { createTestHarness } from "wrangler";
import fonts from "../../dist/worker/fonts.json" with { type: "json" };
import { presets } from "../src/presets.js";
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

test("named sets select kana, Latin, digits, symbols and JIS levels independently", async () => {
  for (const [name, include, exclude] of [
    ["hiragana", "あぱー゙", "ア漢0"],
    ["katakana", "パーㇰｱﾞ", "あ漢0"],
    ["latin", "AzéＡ ", "あ1漢"],
    ["digits", "09０９", "a一!"],
    ["symbols", "「」。！？¥%々 ", "あA0≒"],
    ["jis1", "亜漢字", "髙弌"],
    ["jis2", "弌", "亜あA"],
  ]) {
    const chars = characters(await subset({ sets: [name] }));
    for (const ch of include) assert.ok(chars.has(ch), name + " should include " + ch);
    for (const ch of exclude) assert.ok(!chars.has(ch), name + " should exclude " + ch);
  }
  assert.equal([...fonts.sets.jis1].length, 2965);
  assert.equal([...fonts.sets.jis2].length, 3390);
  for (const sets of Object.values(presets)) {
    const text = sets.map(name => fonts.sets[name]).join("");
    const direct = await subset({ sets });
    assert.deepEqual(characters(direct), new Set(text));
    assert.deepEqual(direct, await subset({ text }));
    const res = await server.fetch(path + "?sets=" + sets.join(","));
    assert.equal(res.status, 200);
    assert.deepEqual(new Uint8Array(await res.arrayBuffer()), direct);
  }
});

test("a GET unions text and sets and canonicalizes their order for caching", async () => {
  const expected = await subset({ sets: ["digits", "hiragana"], text: "𠮷は\u3099" });
  const res = await server.fetch(path + "?sets=digits,hiragana&text=𠮷は\u3099");
  assert.deepEqual(new Uint8Array(await res.arrayBuffer()), expected);
  assert.ok(characters(expected).has("ば"));
  let mode;
  for (let i = 0; i < 20 && mode !== "hit"; i++) {
    await delay(10);
    const next = await server.fetch(path + "?text=は\u3099𠮷&sets=hiragana,digits,hiragana");
    mode = next.headers.get("X-Subset");
    assert.deepEqual(new Uint8Array(await next.arrayBuffer()), expected);
  }
  assert.equal(mode, "hit");
  const other = await server.fetch(path + "?text=は\u3099𠮷&sets=digits");
  assert.notEqual(other.headers.get("X-Subset"), "hit");
  assert.ok(!characters(await other.arrayBuffer()).has("あ"));
});

test("long text can supplement a named set without using a shared cache", async () => {
  const text = "𠮷テスト".repeat(2500);
  const sets = ["jis1"];
  const expected = await subset({ text: "テスト𠮷", sets });
  for (let i = 0; i < 2; i++) {
    const res = await post(text, "?sets=jis1");
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Cache-Control"), "private, no-store");
    assert.notEqual(res.headers.get("X-Subset"), "hit");
    assert.deepEqual(new Uint8Array(await res.arrayBuffer()), expected);
  }
  const options = await server.fetch(path, { method: "OPTIONS" });
  assert.match(options.headers.get("Access-Control-Allow-Methods"), /POST/);
});

test("POST with sets reports distinct missing code points with bounded headers", async () => {
  const text = Array.from({ length: 300 }, (_, i) => String.fromCodePoint(0xf0000 + i)).join("");
  const res = await post(text.repeat(3) + "\r\n\t", "?sets=digits");
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("X-Subset-Missing-Count"), "300");
  const codes = res.headers.get("X-Subset-Missing").split(",");
  assert.equal(codes.length, 16);
  assert.equal(codes[0], "U+F0000");
  assert.equal(codes[15], "U+F000F");
  assert.deepEqual(new Uint8Array(await res.arrayBuffer()), await subset({ sets: ["digits"] }));
});

test("prebuilt-only mode serves exact selections and never drops extra text", async () => {
  const file = new URL(import.meta.resolve("harfbuzzjs/dist/harfbuzz-subset.wasm"));
  const service = createService(await WebAssembly.compile(await readFile(file)));
  const request = query => service.fetch(new Request("http://localhost" + path + query), {
    preset: async file => file,
  });
  for (const [name, sets] of Object.entries(presets)) {
    const res = await request("?sets=" + [...sets].reverse().join(","));
    assert.equal(res.headers.get("X-Subset"), "preset");
    assert.equal(await res.text(), "/_presets/" + name + path);
  }
  assert.equal((await request("?sets=jis1&text=𠮷")).status, 403);
  assert.equal((await request("?sets=digits")).status, 403);
});

test("invalid sets, ambiguous requests, invalid UTF-8 and large bodies fail explicitly", async () => {
  for (const sets of ["jis1", ["constructor"], ["jis3"], [1], []]) {
    await assert.rejects(subset({ sets }), { status: 400 });
  }
  for (const query of ["?sets=", "?sets=x", "?sets=jis1,", "?sets=jis1&sets=jis2", "?sets=digits&bad=1"]) {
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
