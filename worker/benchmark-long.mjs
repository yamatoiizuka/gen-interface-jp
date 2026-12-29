import fonts from "../dist/worker/fonts.json" with { type: "json" };

const origin = process.argv[2];
const subset = !origin && (await import("./src/node.js")).subset;
const phrase = "日本語のOGP画像を作る";
const first = fonts.presets.jis1;
const kanji = [...first].filter(ch => /\p{Unified_Ideograph}/u.test(ch)).join("");
const repeat = (text, n) => text.repeat(Math.ceil(n / text.length)).slice(0, n);
const cases = [
  ["short", { text: phrase }],
  ["repeat-10k", { text: repeat(phrase, 10000) }],
  ["repeat-100k", { text: repeat(phrase, 100000) }],
  ["kanji-256", { text: kanji.slice(0, 256) }],
  ["kanji-1024", { text: kanji.slice(0, 1024) }],
  ["jis1-text", { text: first }],
  ["jis1-10k", { text: repeat(first, 10000) }],
  ...Object.keys(fonts.presets).map(preset => [preset, { preset }]),
  ["jis1-plus-text", { preset: "jis1", text: "𠮷" }],
  ["full-cmap", { text: fonts.characters }],
];

async function measure(family, weight, { text, preset }) {
  if (!origin) {
    const start = process.threadCpuUsage();
    const data = await subset({ family, weight, text, preset });
    const cpu = process.threadCpuUsage(start);
    return { bytes: data.length, ms: (cpu.user + cpu.system) / 1000 };
  }
  // POST text cases, including short controls, to bypass the GET cache.
  const url = new URL(`/${family}/${weight}.ttf`, origin);
  if (preset) url.searchParams.set("preset", preset);
  const start = performance.now();
  const res = await fetch(url, {
    method: text ? "POST" : "GET", body: text, signal: AbortSignal.timeout(30000),
  });
  const data = await res.arrayBuffer();
  const ms = performance.now() - start;
  const valid = res.ok && data.byteLength >= 12 && new DataView(data).getUint32(0) === 0x00010000;
  return {
    status: res.status, ray: res.headers.get("cf-ray")?.split("-")[0],
    mode: valid ? res.headers.get("x-subset") : "error", bytes: data.byteLength, ms,
  };
}

const from = Date.now();
const log = [];
for (const family of ["normal", "display"]) {
  for (let weight = 100; weight <= 800; weight += 100) {
    // Warm both sources. An HTTP server can still evict them between calls.
    await measure(family, weight, { text: "𠮷" });
    await measure(family, weight, { text: "日本語" });
    for (let round = 0; round < (origin ? 1 : 10); round++) {
      for (const [name, input] of cases) {
        log.push({ family, weight, name, ...await measure(family, weight, input) });
      }
    }
  }
}
const to = Date.now();
const metric = origin ? "httpElapsedMs" : "nodeThreadCpuMs";
const maxRssKiB = origin ? undefined : process.resourceUsage().maxRSS;
console.error(metric, maxRssKiB ? `(whole Node process peak RSS: ${maxRssKiB} KiB)` : "(includes network)");
for (const [name, { text = "", preset }] of cases) {
  const unique = new Set(text + (fonts.presets[preset] ?? "")).size;
  const rows = log.filter(row => row.name === name && row.mode !== "error");
  const times = rows.map(r => r.ms).sort((a, b) => a - b);
  const mid = Math.floor(times.length / 2);
  const median = times.length % 2 ? times[mid] : (times[mid - 1] + times[mid]) / 2;
  const p95 = times[Math.ceil(times.length * 0.95) - 1];
  const bytes = rows.find(r => r.family === "normal" && r.weight === 400)?.bytes;
  console.error(`${name}  unique=${unique}  regularBytes=${bytes}  n=${times.length}  median=${median.toFixed(3)}  p95=${p95?.toFixed(3)}`);
}
console.log(JSON.stringify({ from, to, metric, maxRssKiB, log }, null, 2));
if (log.some(row => row.mode === "error")) process.exitCode = 1;
