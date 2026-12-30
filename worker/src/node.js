import { readFile } from "node:fs/promises";
import { createService } from "./service.js";

const file = new URL(import.meta.resolve("harfbuzzjs/dist/harfbuzz-subset.wasm"));
const service = createService(await WebAssembly.compile(await readFile(file)));
const assets = new URL("../../dist/worker/assets/", import.meta.url);
const read = path => readFile(new URL("." + path, assets));

/** Generate a static TTF locally, without sending its text over HTTP. */
export function subset(options) {
  return service.subset(options, read);
}

/** Fetch-compatible handler for an existing Node.js server. */
export function handleRequest(request) {
  return service.fetch(request, { read, allowLarge: true });
}
