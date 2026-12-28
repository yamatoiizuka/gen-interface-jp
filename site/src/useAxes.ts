import { useState } from "react";
import { HAS_VARIABLE } from "./config";
import { usePreviewFont } from "./usePreviewFont";
import { DEFAULT_PNWD, DISPLAY, nearest, NORMAL, STOPS, variableStyle, VF_FAMILY } from "./variable";

const FAMILIES = {
  normal: "Gen Interface JP",
  display: "Gen Interface JP Display",
  variable: VF_FAMILY,
};
export type FontMode = keyof typeof FAMILIES;

export function useAxes(startVariable = false) {
  const [mode, setMode] = useState<FontMode>(HAS_VARIABLE && startVariable ? "variable" : "normal");
  const [axes, setAxes] = useState({ wght: 400, opsz: NORMAL, pnwd: DEFAULT_PNWD });
  const variable = mode === "variable";
  const display = mode === "display";
  const family = FAMILIES[mode];

  // Snap only the displayed values, keeping precise settings across mode changes.
  const staticWeight = nearest(STOPS.wght, axes.wght);
  const values = variable ? axes : {
    wght: staticWeight, opsz: display ? DISPLAY : NORMAL, pnwd: DEFAULT_PNWD,
  };
  const { ref, shown, warm } = usePreviewFont(family, values.wght);
  const previewStyle = shown.family === VF_FAMILY
    ? variableStyle(axes)
    : { fontFamily: `"${shown.family}", sans-serif`, fontWeight: shown.weight };

  function warmMode(next: FontMode) {
    if (next !== mode) warm(FAMILIES[next], staticWeight);
  }

  function change(axis: keyof typeof axes, value: number) {
    // The two static opsz stops select the same faces as the radios.
    if (!variable && axis === "opsz") {
      setMode(value === DISPLAY ? "display" : "normal");
      return;
    }
    setAxes((previous) => ({ ...previous, [axis]: value }));
  }

  return { ref, previewStyle, family, mode, display, variable, values, setMode, warmMode, change };
}
