import fonts from "../../dist/worker/fonts.json" with { type: "json" };
import { checkCharacters } from "./check/characters.mjs";
import { attachMissing, missingHeaders, warnMissing } from "./warnings.js";
import { selectionError } from "./check/presets.mjs";
import { createSubsetter, presetCoverage, sourcePath } from "./subset.js";

const coverage = new Set(fonts.characters);
const route = /^\/(normal|display)\/[1-8]00\.ttf$/;
const maxBody = 512 * 1024;
const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Expose-Headers": `X-Subset, X-Font-Version, ${missingHeaders}`,
};

class InputError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function checkPath(path) {
  if (!route.test(path)) {
    throw new InputError(404, "Use /normal/{weight}.ttf or /display/{weight}.ttf (100 to 800 by 100).");
  }
}

function selection(options) {
  const error = selectionError(options);
  if (error) throw new InputError(400, error);
  const { text = "", preset } = options;
  // Check only the literal input. Extra NFC forms (e.g. は + U+3099 → ば)
  // may be useful for shaping but are not characters the caller requested.
  const chars = new Set();
  const { missing } = checkCharacters(text, coverage, chars);
  const composed = text.normalize("NFC");
  if (composed !== text) {
    for (const ch of composed) if (coverage.has(ch)) chars.add(ch);
  }
  if (preset && chars.size) {
    const included = presetCoverage(preset);
    for (const ch of chars) if (included.has(ch)) chars.delete(ch);
  }
  if (!preset && !chars.size) {
    throw new InputError(422, "No supported characters in text.");
  }
  return { chars, missing, preset };
}

async function readText(request) {
  const type = request.headers.get("content-type") || "";
  if (!/^text\/plain(?:\s*;\s*charset\s*=\s*(?:"utf-8"|utf-8))?$/i.test(type)) {
    throw new InputError(415, "Send UTF-8 text/plain.");
  }
  const tooLarge = new InputError(413, "Send at most 512 KiB of UTF-8 text.");
  if (Number(request.headers.get("content-length")) > maxBody) throw tooLarge;
  if (!request.body) return "";

  // Check the stream too. Content-Length can be absent for a chunked upload.
  const reader = request.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let text = "";
  let size = 0;
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) return text + decoder.decode();
      size += value.byteLength;
      if (size > maxBody) throw tooLarge;
      text += decoder.decode(value, { stream: true });
    }
  } catch (cause) {
    if (cause instanceof InputError) throw cause;
    throw new InputError(400, "Invalid UTF-8 body.");
  } finally {
    reader.releaseLock();
  }
}

function error(status, message, headers = {}) {
  return Response.json({ error: message }, {
    status,
    headers: { ...cors, ...headers, "Cache-Control": "no-store" },
  });
}

function ttf(bytes, mode, post = false) {
  return new Response(bytes, {
    headers: {
      ...cors,
      "Content-Type": "font/ttf",
      "Cache-Control": post ? "private, no-store" : "public, max-age=86400",
      "X-Content-Type-Options": "nosniff",
      "X-Font-Version": fonts.version,
      "X-Subset": mode,
      Link: '</OFL.txt>; rel="license"',
    },
  });
}

export function createService(module) {
  const subsetter = createSubsetter(module);

  function generate(path, { chars, preset }, read) {
    // Expand the preset only after a cache miss. Keep cache keys small.
    if (preset) {
      for (const ch of fonts.presets[preset]) chars.add(ch);
    }
    const source = sourcePath(path, chars);
    return subsetter(source, chars, () => read(source));
  }

  async function serve(request, url, { read, cache, waitUntil, allowLarge, readPreset }) {
    const path = url.pathname;
    const post = request.method === "POST";
    const params = url.searchParams;
    const allowed = Number(params.has("preset")) + Number(!post && params.has("text"));
    if (params.size !== allowed) {
      throw new InputError(400, "Supply preset once and text once (in the body for POST).");
    }
    const text = post ? await readText(request) : params.get("text") ?? "";
    if (!post && [...text].length > 256) {
      throw new InputError(413, "Use at most 256 Unicode code points with GET.");
    }
    const input = selection({ text, preset: params.get("preset") ?? undefined });
    if (input.preset && !input.chars.size && readPreset) {
      const bytes = await readPreset(`/_presets/${input.preset}${path}`);
      return attachMissing(ttf(bytes, "preset", post), input.missing);
    }
    if (input.preset && !allowLarge) {
      throw new InputError(403, "Dynamic presets are disabled on this server.");
    }
    let key;
    if (!post && cache) {
      key = new URL(`/_cache/v4/${fonts.version}${path}`, url);
      if (input.preset) key.searchParams.set("preset", input.preset);
      key.searchParams.set("text", [...input.chars].sort().join(""));
      const cached = await cache.match(key.href);
      if (cached) {
        const response = new Response(cached.body, cached);
        response.headers.set("X-Subset", "hit");
        return attachMissing(response, input.missing);
      }
    }
    const { bytes, resident } = await generate(path, input, read);
    const response = ttf(bytes, resident ? "generate" : "load", post);
    if (key) {
      waitUntil(cache.put(key.href, response.clone()).catch(() => {
        console.warn("Failed to cache subset");
      }));
    }
    // Different requests may share the same TTF. Cache only the font,
    // then attach this request's diagnostics to the caller's response.
    return attachMissing(response, input.missing);
  }

  return {
    async subset(options = {}, read) {
      const { family = "normal", weight = 400 } = options;
      const path = `/${family}/${weight}.ttf`;
      checkPath(path);
      const input = selection(options);
      const { bytes } = await generate(path, input, read);
      warnMissing(input.missing, options.onMissing);
      return bytes;
    },

    async fetch(request, platform) {
      const url = new URL(request.url);
      const license = url.pathname === "/OFL.txt";
      const post = platform.allowLarge && !license;
      const methods = post ? "GET, HEAD, POST, OPTIONS" : "GET, HEAD, OPTIONS";
      if (request.method === "OPTIONS") {
        return new Response(null, {
          status: 204,
          headers: { ...cors, "Access-Control-Allow-Methods": methods, "Access-Control-Allow-Headers": "Content-Type" },
        });
      }
      if (!["GET", "HEAD"].includes(request.method) && !(post && request.method === "POST")) {
        return error(405, "Method not allowed.", { Allow: methods });
      }
      try {
        if (!license) checkPath(url.pathname);
        const response = license
          ? new Response(await platform.read("/OFL.txt"), {
            headers: { ...cors, "Content-Type": "text/plain; charset=utf-8" },
          })
          : await serve(request, url, platform);
        return request.method === "HEAD" ? new Response(null, response) : response;
      } catch (cause) {
        if (cause instanceof InputError) return error(cause.status, cause.message);
        console.error("Subset generation failed", cause.message);
        return error(500, "Could not produce the requested subset.");
      }
    },
  };
}
