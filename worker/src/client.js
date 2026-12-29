import { warnFromHeaders } from "./warnings.js";

/** Generate a TTF on a self-hosted server or Cloudflare Worker. */
export async function subset({ origin, family = "normal", weight = 400, text = "", sets = [], signal } = {}) {
  origin ??= typeof process !== "undefined" ? process.env?.SUBSET_ORIGIN : undefined;
  if (!origin) throw new TypeError("Provide origin or set SUBSET_ORIGIN to the subset server URL.");
  const url = new URL(origin);
  if (!["http:", "https:"].includes(url.protocol)) {
    throw new TypeError("The subset server URL must use HTTP or HTTPS.");
  }
  url.pathname = `/${encodeURIComponent(family)}/${encodeURIComponent(weight)}.ttf`;
  if (typeof text !== "string" || !Array.isArray(sets) ||
      sets.some(name => typeof name !== "string" || !name || name.includes(","))) {
    throw new TypeError("Expected a text string and an array of set names.");
  }
  // A code point uses at most two UTF-16 units. Avoid spreading long documents.
  const post = text.length > 2 * 256 || [...text].length > 256;
  url.search = "";
  if (sets.length) url.searchParams.set("sets", sets.join(","));
  if (text && !post) url.searchParams.set("text", text);
  const response = await fetch(url, post ? { method: "POST", body: text, signal } : { signal });
  if (!response.ok || response.headers.get("content-type") !== "font/ttf") {
    throw new Error(`Expected a TTF from the subset API (HTTP ${response.status})`);
  }
  const bytes = new Uint8Array(await response.arrayBuffer());
  warnFromHeaders(response.headers);
  return bytes;
}
