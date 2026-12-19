import type { CSSProperties } from "react";

export const VF_FAMILY = "Gen Interface JP VF";
export const DEFAULT_AXES = { wght: 450, opsz: 23 };
export type Axes = typeof DEFAULT_AXES;

export function variableStyle({ wght, opsz }: Axes): CSSProperties {
  return {
    fontFamily: `"${VF_FAMILY}", sans-serif`,
    fontWeight: wght,
    fontOpticalSizing: "none",
    fontVariationSettings: `"opsz" ${opsz}`,
  };
}
