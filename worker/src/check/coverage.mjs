import { checkCharacters } from "./characters.mjs";
import { presetError } from "./presets.mjs";

export function coverageTable(data, preset) {
  const error = presetError(preset);
  if (error) throw new TypeError(error);
  return new Set(preset ? data.presets[preset] : data.characters);
}

// Build only the lookup tables used by this process.
export function createChecker(data) {
  const tables = new Map();
  return function check(text, { preset } = {}) {
    if (typeof text !== "string") throw new TypeError("Expected a string to check.");
    if (!tables.has(preset)) tables.set(preset, coverageTable(data, preset));
    return checkCharacters(text, tables.get(preset));
  };
}
