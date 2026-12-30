// Public entry point of the generated npm package.
import data from "./check/coverage.json" with { type: "json" };
import { createChecker } from "./check/coverage.mjs";

export { subset } from "./client.js";
export const check = /* @__PURE__ */ createChecker(data);
