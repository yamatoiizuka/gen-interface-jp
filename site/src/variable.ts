import type { CSSProperties } from "react";
import { HAS_PNWD } from "./config";

export const VF_FAMILY = "Gen Interface JP VF";
export const NORMAL = 14;
export const DISPLAY = 32;
export const DEFAULT_PNWD = 83;
export const WEIGHT_NAMES: Record<number, string> = {
  100: "Thin",
  200: "ExtraLight",
  300: "Light",
  400: "Regular",
  500: "Medium",
  600: "SemiBold",
  700: "Bold",
  800: "ExtraBold",
};

export const STOPS = {
  wght: Object.keys(WEIGHT_NAMES).map(Number),
  opsz: [NORMAL, DISPLAY],
  PNWD: [DEFAULT_PNWD],
};

export function nearest(stops: number[], value: number) {
  return stops.reduce((a, b) => Math.abs(b - value) <= Math.abs(a - value) ? b : a);
}

export type Axes = { wght: number; opsz: number; pnwd: number };

export function variableStyle({ wght, opsz, pnwd }: Axes): CSSProperties {
  return {
    fontFamily: `"${VF_FAMILY}", sans-serif`,
    fontWeight: wght,
    fontOpticalSizing: "none",
    fontVariationSettings: HAS_PNWD
      ? `"opsz" ${opsz}, "PNWD" ${pnwd}`
      : `"opsz" ${opsz}`,
  };
}
