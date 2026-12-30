import wasm from "harfbuzzjs/dist/harfbuzz-subset.wasm";
import { createService } from "./service.js";

const service = createService(wasm);

export default {
  fetch(request, env, ctx) {
    async function asset(path) {
      const res = await env.ASSETS.fetch(new URL(path, request.url));
      if (!res.ok) throw new Error(`Font asset returned ${res.status}`);
      return res;
    }
    return service.fetch(request, {
      read: async path => new Uint8Array(await (await asset(path)).arrayBuffer()),
      readPreset: env.PREBUILT === "true" ? async path => (await asset(path)).body : undefined,
      cache: caches.default,
      allowLarge: env.LONG_SUBSETS === "true",
      waitUntil: task => ctx.waitUntil(task),
    });
  },
};
