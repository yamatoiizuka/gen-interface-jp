import fonts from "../../dist/worker/fonts.json" with { type: "json" };
import { createSubsetter } from "./subset.js";

const coverage = new Set(fonts.characters);
const route = /^\/(normal|display)\/[1-8]00\.ttf$/;
const methods = "GET, HEAD, OPTIONS";
const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Expose-Headers": "X-Subset, X-Font-Version",
};

class InputError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function parse(path, text) {
  if (!route.test(path)) {
    throw new InputError(404, "Use /normal/{weight}.ttf or /display/{weight}.ttf (100 to 800 by 100).");
  }
  if (typeof text !== "string" || !text) {
    throw new InputError(400, "Supply one non-empty text query parameter.");
  }
  if ([...text].length > 256) {
    throw new InputError(413, "Use at most 256 Unicode code points.");
  }
  // Shapers can compose は + U+3099 into ば when its glyph exists. Keep both
  // the literal code points and the composed forms before sorting for cache.
  const chars = [...new Set(text + text.normalize("NFC"))].sort();
  if (!chars.some(ch => coverage.has(ch))) {
    throw new InputError(422, "No supported characters in text.");
  }
  return chars;
}

function error(status, message, headers = {}) {
  return Response.json({ error: message }, {
    status,
    headers: { ...cors, ...headers, "Cache-Control": "no-store" },
  });
}

export function createService(module) {
  const generate = createSubsetter(module);

  async function serve(url, { read, cache, waitUntil }) {
    const path = url.pathname;
    const params = url.searchParams;
    const chars = parse(path, params.size === 1 ? params.get("text") : null);
    const key = new URL(`/_cache/v1/${fonts.version}${path}`, url);
    key.searchParams.set("text", chars.join(""));
    const cached = await cache?.match(key.href);
    if (cached) {
      const response = new Response(cached.body, cached);
      response.headers.set("X-Subset", "hit");
      return response;
    }
    const { bytes, resident } = await generate(path, chars, () => read(`/_fonts${path}`));
    const response = new Response(bytes, {
      headers: {
        ...cors,
        "Content-Type": "font/ttf",
        "Cache-Control": "public, max-age=86400",
        "X-Content-Type-Options": "nosniff",
        "X-Font-Version": fonts.version,
        "X-Subset": resident ? "generate" : "load",
        Link: '</OFL.txt>; rel="license"',
      },
    });
    if (cache) {
      waitUntil(cache.put(key.href, response.clone()).catch(() => {
        console.warn("Failed to cache subset");
      }));
    }
    return response;
  }

  return {
    async subset({ family = "normal", weight = 400, text }, read) {
      const path = `/${family}/${weight}.ttf`;
      const chars = parse(path, text);
      const { bytes } = await generate(path, chars, () => read(`/_fonts${path}`));
      return bytes;
    },

    async fetch(request, platform) {
      const url = new URL(request.url);
      if (request.method === "OPTIONS") {
        return new Response(null, {
          status: 204,
          headers: { ...cors, "Access-Control-Allow-Methods": methods },
        });
      }
      if (request.method !== "GET" && request.method !== "HEAD") {
        return error(405, "Method not allowed.", { Allow: methods });
      }
      try {
        const response = url.pathname === "/OFL.txt"
          ? new Response(await platform.read("/OFL.txt"), {
            headers: { ...cors, "Content-Type": "text/plain; charset=utf-8" },
          })
          : await serve(url, platform);
        return request.method === "HEAD" ? new Response(null, response) : response;
      } catch (cause) {
        if (cause instanceof InputError) return error(cause.status, cause.message);
        console.error("Subset generation failed", cause.message);
        return error(500, "Could not produce the requested subset.");
      }
    },
  };
}
