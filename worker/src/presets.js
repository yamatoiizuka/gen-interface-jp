import fonts from "../../dist/worker/fonts.json" with { type: "json" };

export const presets = {
  "jis1-kanji": ["jis1"],
  "jis1-ui": fonts.titleSets,
  "jis12-kanji": ["jis1", "jis2"],
};
