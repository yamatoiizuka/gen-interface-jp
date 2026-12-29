/** Request a static TTF from a Worker or a self-hosted HTTP endpoint. */
export async function fetchSubset(origin, { family = "normal", weight = 400, text, signal }) {
  const url = new URL(origin);
  url.pathname = `/${encodeURIComponent(family)}/${encodeURIComponent(weight)}.ttf`;
  url.search = new URLSearchParams({ text: text ?? "" });
  const response = await fetch(url, { signal });
  if (!response.ok || response.headers.get("content-type") !== "font/ttf") {
    throw new Error(`Expected a TTF from the subset API (HTTP ${response.status})`);
  }
  return new Uint8Array(await response.arrayBuffer());
}
