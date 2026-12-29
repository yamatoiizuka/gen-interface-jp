// Shared by the CLI, npm client and generator, independent of font data.
const presets = {
  kana: "Hiragana, katakana, halfwidth kana and Japanese punctuation",
  latin: "Latin letters, accents and Western punctuation",
  jis1: "Kana, Latin, symbols and JIS level 1 kanji",
  jis2: "All of jis1 plus JIS level 2 kanji",
};
export const presetHelp = Object.entries(presets)
  .map(([name, description]) => name.padEnd(7) + description)
  .concat("All presets include digits and spaces.")
  .join("\n                     ");

export function presetError(preset) {
  if (preset !== undefined && (typeof preset !== "string" || !Object.hasOwn(presets, preset))) {
    return `Choose one preset (${Object.keys(presets).join(", ")}).`;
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
