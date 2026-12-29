import data from "./coverage.json" with { type: "json" };
import { checkCharacters } from "./characters.mjs";

// Defer allocation so consumers that only request subsets never build the set.
let characters;

/** Check literal Unicode code points, counting repeated occurrences in the ratio. */
export function check(text) {
  if (typeof text !== "string") throw new TypeError("Expected a string to check.");
  characters ??= new Set(data.characters);
  return checkCharacters(text, characters);
}
