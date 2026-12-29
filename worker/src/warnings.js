import { codePoint, describeCharacter } from "./check/characters.mjs";

// Bound headers and log output even for large documents. Never log the text.
const limit = 16;
const codesHeader = "X-Subset-Missing";
const countHeader = "X-Subset-Missing-Count";
export const missingHeaders = `${codesHeader}, ${countHeader}`;

export function attachMissing(response, missing) {
  if (missing.length) {
    response.headers.set(codesHeader, missing.slice(0, limit).map(codePoint).join(","));
    response.headers.set(countHeader, String(missing.length));
  }
  return response;
}

export function warnMissing(missing, onMissing, total = missing.length) {
  if (!missing.length) return;
  if (onMissing) {
    onMissing(missing, total);
    return;
  }
  const labels = missing.slice(0, limit).map(describeCharacter);
  const more = total > labels.length ? ` (+${total - labels.length} more)` : "";
  console.warn(`[gen-interface-jp] Missing characters in subset: ${labels.join(", ")}${more}`);
}

export function warnFromHeaders(headers, onMissing) {
  const codes = headers.get(codesHeader);
  if (!codes) return;
  const missing = [];
  for (const token of codes.split(",", limit)) {
    const match = /^U\+([0-9a-f]{4,6})$/i.exec(token.trim());
    if (!match) continue;
    const cp = parseInt(match[1], 16);
    if (cp <= 0x10ffff) missing.push(String.fromCodePoint(cp));
  }
  const count = Number(headers.get(countHeader));
  warnMissing(missing, onMissing, Number.isSafeInteger(count) && count > missing.length ? count : missing.length);
}
