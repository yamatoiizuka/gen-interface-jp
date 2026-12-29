// Shared by the npm client and generator without pulling in the font manifest.
export function selectionError({ text = "", preset, sets }) {
  if (sets !== undefined) return "Use preset instead of sets, or supply custom characters in text.";
  if (preset !== undefined && preset !== "jis1" && preset !== "jis2") {
    return "Choose one preset (jis1 or jis2).";
  }
  if (typeof text !== "string" || (!text && !preset)) {
    return "Supply text, a preset, or both.";
  }
}
