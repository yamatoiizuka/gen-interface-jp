import { cmapTable } from "./check/ttf.mjs";
import { selectionError } from "./check/presets.mjs";
import { warnFromHeaders } from "./warnings.js";

function responseError(status, reason) {
  const message = reason ? `HTTP ${status}: ${reason}` : `Expected a TTF from the subset API, got HTTP ${status}`;
  return Object.assign(new Error(message), { status });
}

/** @experimental Generate a TTF on a self-hosted server or Cloudflare Worker. */
export async function subset(options = {}) {
  const { family = "normal", weight = 400, text = "", preset, signal, onMissing } = options;
  const origin = options.origin ?? (typeof process !== "undefined" ? process.env?.SUBSET_ORIGIN : undefined);
  if (!origin) throw new TypeError("Provide origin or set SUBSET_ORIGIN to the subset server URL.");
  const url = new URL(origin);
  if (!["http:", "https:"].includes(url.protocol) || url.href !== url.origin + "/") {
    throw new TypeError("Provide an HTTP or HTTPS origin without a path, credentials, query or fragment.");
  }
  url.pathname = `/${encodeURIComponent(family)}/${encodeURIComponent(weight)}.ttf`;
  const error = selectionError(options);
  if (error) throw new TypeError(error);
  // A code point uses at most two UTF-16 units. Avoid spreading long documents.
  const post = text.length > 2 * 256 || [...text].length > 256;
  if (preset) url.searchParams.set("preset", preset);
  if (text && !post) url.searchParams.set("text", text);
  const response = await fetch(url, post ? { method: "POST", body: text, signal } : { signal });
  const type = response.headers.get("content-type")?.split(";")[0].trim().toLowerCase();
  if (response.status !== 200 || type !== "font/ttf") {
    const body = type === "application/json" ? await response.json().catch(() => null) : null;
    throw responseError(response.status, typeof body?.error === "string" ? body.error : undefined);
  }
  const bytes = new Uint8Array(await response.arrayBuffer());
  try {
    cmapTable(bytes);
  } catch (cause) {
    throw responseError(response.status, cause.message);
  }
  warnFromHeaders(response.headers, onMissing);
  return bytes;
}
