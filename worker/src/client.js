import { selectionError } from "./presets.js";
import { warnFromHeaders } from "./warnings.js";

/** Generate a TTF on a self-hosted server or Cloudflare Worker. */
export async function subset(options = {}) {
  const { family = "normal", weight = 400, text = "", preset, signal } = options;
  const origin = options.origin ?? (typeof process !== "undefined" ? process.env?.SUBSET_ORIGIN : undefined);
  if (!origin) throw new TypeError("Provide origin or set SUBSET_ORIGIN to the subset server URL.");
  const url = new URL(origin);
  if (!["http:", "https:"].includes(url.protocol)) {
    throw new TypeError("The subset server URL must use HTTP or HTTPS.");
  }
  url.pathname = `/${encodeURIComponent(family)}/${encodeURIComponent(weight)}.ttf`;
  const error = selectionError(options);
  if (error) throw new TypeError(error);
  // A code point uses at most two UTF-16 units. Avoid spreading long documents.
  const post = text.length > 2 * 256 || [...text].length > 256;
  url.search = "";
  if (preset) url.searchParams.set("preset", preset);
  if (text && !post) url.searchParams.set("text", text);
  const response = await fetch(url, post ? { method: "POST", body: text, signal } : { signal });
  if (!response.ok || response.headers.get("content-type") !== "font/ttf") {
    throw new Error(`Expected a TTF from the subset API (HTTP ${response.status})`);
  }
  const bytes = new Uint8Array(await response.arrayBuffer());
  warnFromHeaders(response.headers);
  return bytes;
}
