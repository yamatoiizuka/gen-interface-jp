/** Request a static TTF from a Worker or a self-hosted HTTP endpoint. */
export async function fetchSubset(origin, { family = "normal", weight = 400, text = "", sets = [], signal }) {
  const url = new URL(origin);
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
  return new Uint8Array(await response.arrayBuffer());
}
