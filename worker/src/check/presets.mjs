// Shared by the CLI, npm client and generator, independent of font data.
const names = ["jis1", "jis2"];
export const presetHelp = `${names[0]} (UI + JIS level 1) or ${names[1]} (UI + levels 1 and 2).
                     UI includes kana, Latin, digits and symbols.`;

export function presetError(preset) {
  if (preset !== undefined && !names.includes(preset)) {
    return `Choose one preset (${names.join(" or ")}).`;
  }
}

export function selectionError({ text = "", preset, onMissing }) {
  if (onMissing !== undefined && typeof onMissing !== "function") {
    return "onMissing must be a function.";
  }
  if (typeof text !== "string" || (!text && preset === undefined)) {
    return "Supply text, a preset, or both.";
  }
  return presetError(preset);
}
