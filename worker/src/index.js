import wasm from "harfbuzzjs/dist/harfbuzz-subset.wasm";
import { createService } from "./service.js";

const service = createService(wasm);

export default {
  fetch(request, env, ctx) {
    return service.fetch(request, {
      async read(path) {
        const asset = await env.ASSETS.fetch(new URL(path, request.url));
        if (!asset.ok) throw new Error(`Font asset returned ${asset.status}`);
        return new Uint8Array(await asset.arrayBuffer());
      },
      cache: caches.default,
      waitUntil: task => ctx.waitUntil(task),
    });
  },
};
