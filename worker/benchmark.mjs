import { readFileSync } from "node:fs";
import { setTimeout as delay } from "node:timers/promises";
import { createSubsetter, sourcePath } from "./src/subset.js";

const url = process.argv[2];
const local = !url;
const setup = process.threadCpuUsage();
const generator = local && createSubsetter(new WebAssembly.Module(
  readFileSync(new URL(import.meta.resolve("harfbuzzjs/dist/harfbuzz-subset.wasm")))
));
const setupCpu = process.threadCpuUsage(setup);
const setupMs = local ? (setupCpu.user + setupCpu.system) / 1000 : undefined;
const sample = [
  "日本語のOGP画像を作る",
  "Gen Interface JPでつくる、日本語のOGP画像と文字組みの工夫",
  "デジタルインターフェースのための和欧混植書体。新しいウェイトと約物幅の調整、見出しの字間や読みやすさを比較します。Gen Interface JP Display 700",
];
// Add an uncommon set of supported characters to avoid replaying a cached run.
// Reordering a numeric counter would produce collisions after deduplication.
const tag = Array.from({ length: 3 }, () => String.fromCodePoint(0x3041 + Math.floor(Math.random() * 80))).join("");
const log = [];

async function measure(path, text) {
  if (local) {
    const chars = new Set(text + text.normalize("NFC"));
    const source = sourcePath(path, chars);
    const font = readFileSync(`../dist/worker/assets${source}`);
    const start = process.threadCpuUsage();
    const { bytes, resident } = await generator(source, chars, () => font);
    const cpu = process.threadCpuUsage(start);
    return { mode: resident ? "generate" : "load", bytes: bytes.length, ms: (cpu.system + cpu.user) / 1000 };
  }
  const target = new URL(path, url);
  target.searchParams.set("text", text);
  const start = performance.now();
  const response = await fetch(target, { signal: AbortSignal.timeout(15000) });
  const data = await response.arrayBuffer();
  const ms = performance.now() - start;
  const ray = response.headers.get("cf-ray")?.split("-")[0];
  const valid = response.ok && data.byteLength >= 12 && new DataView(data).getUint32(0) === 0x00010000;
  return {
    mode: valid ? response.headers.get("x-subset") : "error",
    status: response.status, ray, bytes: data.byteLength, ms,
  };
}

const paths = [];
for (const family of ["normal", "display"]) {
  for (let weight = 100; weight <= 800; weight += 100) {
    paths.push(`/${family}/${weight}.ttf`);
  }
}

async function record(path, sampleText) {
  const text = local ? sampleText : sampleText + tag;
  log.push({ path, chars: text.length, ...await measure(path, text) });
}

const from = Date.now();
if (!local && process.argv.includes("--loads")) {
  // Cycle through all 16 faces between titles to exceed the four-face LRU.
  // Leave space between requests so live tail logs are less likely to be sampled.
  for (const text of sample) {
    for (const path of paths) {
      await record(path, text);
      await delay(1150);
    }
  }
} else {
  for (const path of paths) {
    for (const text of sample) await record(path, text);
    // Repeat the first sample after the other cache writes have had time to finish.
    if (!local) await record(path, sample[0]);
  }
}
const to = Date.now();
console.error(local
  ? `Node thread CPU ms (excludes disk reads of TTFs, HTTP and Workers runtime); Wasm setup=${setupMs} ms`
  : "HTTP elapsed ms (includes network; use Workers Logs for CPU ms)");
for (const [mode, rows] of Object.entries(Object.groupBy(log, row => row.mode))) {
  const times = rows.map(r => r.ms).sort((a, b) => a - b);
  const pct = q => times[Math.ceil(times.length * q) - 1].toFixed(3);
  const median = (times[(times.length - 1) >> 1] + times[times.length >> 1]) / 2;
  console.error(`${mode}  n=${times.length}  median=${median.toFixed(3)}  p95=${pct(0.95)}  max=${pct(1)}`);
}
console.log(JSON.stringify({ from, to, setupMs, metric: local ? "nodeThreadCpuMs" : "httpElapsedMs", log }, null, 2));
if (log.some(row => row.mode === "error")) process.exitCode = 1;
