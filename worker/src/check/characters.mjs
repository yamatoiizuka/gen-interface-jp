// The offline checker counts repetitions. The subsetter also collects the
// supported characters during the same pass, using the server's own cmap.
export function checkCharacters(text, characters, selected) {
  const missing = new Set();
  let total = 0;
  let matched = 0;
  for (const ch of text) {
    if (ch === "\r" || ch === "\n" || ch === "\t") continue;
    total++;
    if (characters.has(ch)) {
      matched++;
      selected?.add(ch);
    } else {
      missing.add(ch);
    }
  }
  return {
    supported: missing.size === 0,
    missing: [...missing],
    coverage: total ? matched / total : 1,
  };
}

export function codePoint(ch) {
  return "U+" + ch.codePointAt(0).toString(16).toUpperCase().padStart(4, "0");
}

export function describeCharacter(ch) {
  if (/[\p{C}\p{Z}\p{Default_Ignorable_Code_Point}]/u.test(ch)) return codePoint(ch);
  return JSON.stringify(ch) + " (" + codePoint(ch) + ")";
}
