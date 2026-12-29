import assert from "node:assert/strict";
import { once } from "node:events";
import { spawn } from "node:child_process";
import { test } from "node:test";
import { subset, handleRequest } from "../src/node.js";
import { fetchSubset } from "../src/client.js";

test("the Node.js API works without HTTP, and the handler validates requests", async () => {
  const options = { text: "見出しをデザインする" };
  const data = await subset(options);
  assert.ok(data instanceof Uint8Array);
  const res = await handleRequest(new Request("http://localhost/normal/400.ttf?text=" + options.text));
  assert.deepEqual(data, new Uint8Array(await res.arrayBuffer()));
  await assert.rejects(subset({ ...options, family: "variable" }), { status: 404 });
  await assert.rejects(subset({ text: "" }), { status: 400 });
  await assert.rejects(subset({ text: "🍎" }), { status: 422 });
});

test("the standalone HTTP server and the client agree with the local API", { timeout: 10000 }, async t => {
  const child = spawn(process.execPath, ["server.js"], {
    env: { ...process.env, HOST: "127.0.0.1", PORT: "0" },
    stdio: ["ignore", "pipe", "inherit"],
  });
  t.after(() => child.kill());
  const [line] = await once(child.stdout, "data");
  const [origin] = line.toString().match(/http:\/\/127\.0\.0\.1:\d+/);
  const options = { family: "display", weight: 800, text: "C++ と & と # と？" };
  assert.deepEqual(await fetchSubset(origin, options), await subset(options));
  for (const input of [
    { sets: ["jis1"] },
    { sets: ["digits", "latin"], text: "本日" },
    { text: "長い本文𠮷".repeat(25000) },
    { sets: ["hiragana", "katakana"], text: "東京".repeat(5000) },
  ]) {
    assert.deepEqual(await fetchSubset(origin, input), await subset(input));
  }
  await assert.rejects(fetchSubset(origin, { text: "あ".repeat(180000) }), /413/);
  await assert.rejects(fetchSubset(origin, { ...options, weight: 900 }), /404/);
  await assert.rejects(fetchSubset(origin, {}), /400/);
});

test("a streamed body can split a code point and cannot bypass the byte limit", async () => {
  const request = chunks => handleRequest(new Request("http://localhost/normal/400.ttf", {
    method: "POST", headers: { "Content-Type": "text/plain" }, duplex: "half",
    body: new ReadableStream({
      start(controller) {
        for (const chunk of chunks) controller.enqueue(chunk);
        controller.close();
      },
    }),
  }));
  const bytes = new TextEncoder().encode("𠮷");
  const split = await request([bytes.slice(0, 2), bytes.slice(2)]);
  assert.deepEqual(new Uint8Array(await split.arrayBuffer()), await subset({ text: "𠮷" }));
  const large = await request([new Uint8Array(512 * 1024), bytes]);
  assert.equal(large.status, 413);
});
