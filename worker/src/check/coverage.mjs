import { presetError } from "./presets.mjs";

export function coverageTable(data, preset) {
  const error = presetError(preset);
  if (error) throw new TypeError(error);
  return new Set(preset ? data.presets[preset] : data.characters);
}
