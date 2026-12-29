import assert from "node:assert/strict";
import { once } from "node:events";
import { execFile, spawn } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { promisify } from "node:util";
import { test } from "node:test";
import { subset, handleRequest } from "../src/node.js";
import { subset as requestSubset } from "../src/client.js";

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

async function startServer(t) {
  const child = spawn(process.execPath, ["server.js"], {
    env: { ...process.env, HOST: "127.0.0.1", PORT: "0" },
    stdio: ["ignore", "pipe", "inherit"],
  });
  t.after(() => child.kill());
  const [line] = await once(child.stdout, "data");
  const [origin] = line.toString().match(/http:\/\/127\.0\.0\.1:\d+/);
  return origin;
}

test("local and HTTP subset warn once on partial coverage and keep the TTF", async t => {
  const origin = await startServer(t);
  const warn = t.mock.method(console, "warn", () => {});
  const plain = await subset({ text: "温度23℃𠮷" });
  const message = '[gen-interface-jp] Missing characters in subset: "≒" (U+2252), "😊" (U+1F60A)';
  for (const generate of [subset, options => requestSubset({ origin, ...options })]) {
    warn.mock.resetCalls();
    assert.deepEqual(await generate({ text: "温度23℃𠮷\r\n\t" }), plain);
    assert.equal(warn.mock.callCount(), 0);
    const data = await generate({ text: "温度≒23℃𠮷😊≒😊" });
    assert.deepEqual(data, plain);
    assert.deepEqual(warn.mock.calls.map(c => c.arguments), [[message]]);
    await assert.rejects(generate({ text: "😊" }), /422|No supported characters/);
    assert.equal(warn.mock.callCount(), 1);
  }
});

test("the CLI submits a UTF-8 file with one preset and keeps the last font on failure", async t => {
  const dir = await mkdtemp(join(tmpdir(), "gen-interface-jp-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const origin = await startServer(t);
  const output = join(dir, "out.ttf");
  const input = join(dir, "labels.txt");
  const text = "残り時間𠮷".repeat(100);
  await writeFile(input, text);
  const cli = (...args) => promisify(execFile)(process.execPath, [
    "src/cli.js", "subset", "--origin", origin, "-o", output, ...args,
  ]);
  assert.equal((await cli("--input", input, "--preset", "jis1")).stderr, "");
  await writeFile(input, text + "≒≒");
  const result = await cli("--input", input, "--preset", "jis1");
  assert.equal(result.stdout, "");
  assert.equal(result.stderr.trim(), '[gen-interface-jp] Missing characters in subset: "≒" (U+2252)');
  const expected = await subset({ text, preset: "jis1" });
  assert.deepEqual(new Uint8Array(await readFile(output)), expected);
  await assert.rejects(cli("--preset", "bogus"), /jis1 or jis2/);
  await assert.rejects(cli("--preset", "jis1", "--preset", "jis2"), /only once/);
  await assert.rejects(cli("--text", "a", "--input", input), /only one/);
  assert.deepEqual(new Uint8Array(await readFile(output)), expected);
});

test("the standalone HTTP server and the client agree with the local API", { timeout: 10000 }, async t => {
  const origin = await startServer(t);
  const options = { family: "display", weight: 800, text: "C++ と & と # と？" };
  const previous = process.env.SUBSET_ORIGIN;
  t.after(() => {
    if (previous === undefined) delete process.env.SUBSET_ORIGIN;
    else process.env.SUBSET_ORIGIN = previous;
  });
  delete process.env.SUBSET_ORIGIN;
  await assert.rejects(requestSubset(options), /SUBSET_ORIGIN/);
  process.env.SUBSET_ORIGIN = origin;
  assert.deepEqual(await requestSubset(options), await subset(options));
  process.env.SUBSET_ORIGIN = "invalid";
  for (const input of [
    { preset: "jis1" },
    { preset: "jis2", text: "𠮷" },
    { text: "長い本文𠮷".repeat(25000) },
    { preset: "jis1", text: "東京𠮷".repeat(5000) },
  ]) {
    assert.deepEqual(await requestSubset({ origin, ...input }), await subset(input));
  }
  await assert.rejects(requestSubset({ origin, text: "あ".repeat(180000) }), /413/);
  await assert.rejects(requestSubset({ origin, ...options, weight: 900 }), /404/);
  await assert.rejects(requestSubset({ origin }), /Supply text/);
  await assert.rejects(requestSubset({ origin, preset: ["jis1"] }), /jis1 or jis2/);
  await assert.rejects(requestSubset({ origin, sets: ["jis1"], text: "𠮷" }), /Use preset/);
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
