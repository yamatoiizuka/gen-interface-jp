import fonts from "../../dist/worker/fonts.json" with { type: "json" };

const presets = new Map();

export function presetCoverage(name) {
  if (!presets.has(name)) presets.set(name, new Set(fonts.presets[name]));
  return presets.get(name);
}

const titleCoverage = presetCoverage("jis1");

export function sourcePath(path, chars) {
  // Inspect the actual selection, including NFC forms. Fall back to the full
  // face if even one character is outside the smaller title font.
  const compact = chars.size <= 256 && [...chars].every(ch => titleCoverage.has(ch));
  return (compact ? "/_titles" : "/_fonts") + path;
}

// The subset build exports HarfBuzz's C API directly. Use one Wasm memory per
// isolate. Never keep a Request, a response stream or an I/O promise here.
const READONLY = 1; // hb_memory_mode_t
const NAME_ID = 4; // hb_subset_sets_t
const LAYOUT_FEATURE_TAG = 6;
const MAX_FACES = 4; // ~6 MiB each, inside the module's 65 MiB linear memory.

export function createSubsetter(module) {
  const hb = new WebAssembly.Instance(module).exports;
  hb._initialize();
  const faces = new Map();

  function load(bytes) {
    const ptr = hb.malloc(bytes.byteLength);
    if (!ptr) throw new Error("Cannot allocate font data");
    new Uint8Array(hb.memory.buffer, ptr, bytes.byteLength).set(bytes);
    const blob = hb.hb_blob_create(ptr, bytes.byteLength, READONLY, 0, 0);
    const face = hb.hb_face_create(blob, 0);
    hb.hb_blob_destroy(blob);
    if (face === hb.hb_face_get_empty()) {
      hb.free(ptr);
      throw new Error("Cannot load font");
    }
    // The face references the read-only bytes until eviction.
    return { face, ptr };
  }

  function subset(face, chars) {
    const input = hb.hb_subset_input_create_or_fail();
    if (!input) throw new Error("Cannot allocate subset input");
    let result, blob;
    try {
      const unicodes = hb.hb_subset_input_unicode_set(input);
      for (const ch of chars) hb.hb_set_add(unicodes, ch.codePointAt(0));

      // Keep license and typographic names, plus non-default layout features
      // such as ss09, halt and vhal for the retained glyphs.
      const names = hb.hb_subset_input_set(input, NAME_ID);
      for (const id of [13, 14, 16, 17]) hb.hb_set_add(names, id);
      const features = hb.hb_subset_input_set(input, LAYOUT_FEATURE_TAG);
      hb.hb_set_clear(features);
      hb.hb_set_invert(features);

      result = hb.hb_subset_or_fail(face, input);
      if (!result) throw new Error("Subsetting failed");
      blob = hb.hb_face_reference_blob(result);
      const size = hb.hb_blob_get_length(blob);
      const ptr = hb.hb_blob_get_data(blob, 0);
      if (!size || !ptr) throw new Error("Empty subset");
      // The caller must own the bytes after the blob and face are destroyed.
      return new Uint8Array(hb.memory.buffer, ptr, size).slice();
    } finally {
      if (blob) hb.hb_blob_destroy(blob);
      if (result) hb.hb_face_destroy(result);
      hb.hb_subset_input_destroy(input);
    }
  }

  // Initialize lazy HarfBuzz paths once at module startup. Use a ~6 KiB
  // sample from the same build so this requires no request-time I/O.
  const sample = load(Uint8Array.from(atob(fonts.sample), ch => ch.charCodeAt(0)));
  try {
    subset(sample.face, "日AVe\u0301、𠮷");
  } finally {
    hb.hb_face_destroy(sample.face);
    hb.free(sample.ptr);
  }

  return async function generate(key, chars, readFont) {
    const resident = faces.has(key);
    const bytes = resident ? null : await readFont();
    // Recheck after I/O. Another invocation may have installed this face.
    let entry = faces.get(key);
    if (entry) {
      faces.delete(key);
    } else {
      if (faces.size >= MAX_FACES) {
        const [oldest, { face, ptr }] = faces.entries().next().value;
        faces.delete(oldest);
        hb.hb_face_destroy(face);
        hb.free(ptr);
      }
      entry = load(bytes);
    }
    // No await between lookup and subset, so the face cannot be evicted in use.
    faces.set(key, entry);
    return { bytes: subset(entry.face, chars), resident };
  };
}
