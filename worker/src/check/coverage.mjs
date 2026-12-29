import data from "./coverage.json" with { type: "json" };

// Defer allocation so consumers that only request subsets never build the set.
let characters;

/** Check literal Unicode code points, counting repeated occurrences in the ratio. */
export function check(text) {
  if (typeof text !== "string") throw new TypeError("Expected a string to check.");
  characters ??= new Set(data.characters);
  const missing = new Set();
  let total = 0;
  let matched = 0;
  for (const ch of text) {
    if (ch === "\r" || ch === "\n" || ch === "\t") continue;
    total++;
    if (characters.has(ch)) matched++;
    else missing.add(ch);
  }
  return {
    supported: missing.size === 0,
    missing: [...missing],
    coverage: total ? matched / total : 1,
  };
}
