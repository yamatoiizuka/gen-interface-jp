import type { CSSProperties } from "react";

import { HAS_YAKU } from "./config";

export const VF_FAMILY = "Gen Interface JP VF";
export const DEFAULT_AXES = { wght: 450, opsz: 23, yaku: 83 };
export type Axes = typeof DEFAULT_AXES;

export function variableStyle({ wght, opsz, yaku }: Omit<Axes, "yaku"> & { yaku?: number }): CSSProperties {
  return {
    fontFamily: `"${VF_FAMILY}", sans-serif`,
    fontWeight: wght,
    fontOpticalSizing: "none",
    fontVariationSettings: HAS_YAKU && yaku !== undefined
      ? `"opsz" ${opsz}, "YAKU" ${yaku}`
      : `"opsz" ${opsz}`,
  };
}
