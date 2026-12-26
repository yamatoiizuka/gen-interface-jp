import { useState } from "react";
import { HAS_VARIABLE } from "./config";
import { usePreviewFont } from "./usePreviewFont";
import { DEFAULT_YAKU, DISPLAY, nearest, NORMAL, STOPS, variableStyle, VF_FAMILY } from "./variable";

export function useAxes(startVariable = false) {
  const [variable, setVariable] = useState(HAS_VARIABLE && startVariable);
  const [axes, setAxes] = useState({ wght: 400, opsz: NORMAL, yaku: DEFAULT_YAKU });
  // Snap only the displayed values, keeping precise settings across mode changes.
  const staticWeight = nearest(STOPS.wght, axes.wght);
  const staticOpsz = nearest(STOPS.opsz, axes.opsz);
  const display = staticOpsz === DISPLAY;
  const staticFamily = display ? "Gen Interface JP Display" : "Gen Interface JP";
  const family = variable ? VF_FAMILY : staticFamily;
  const values = variable ? axes : { wght: staticWeight, opsz: staticOpsz, yaku: DEFAULT_YAKU };
  const { ref, shown, warm } = usePreviewFont(family, values.wght);
  const previewStyle = shown.family === VF_FAMILY
    ? variableStyle(axes)
    : { fontFamily: `"${shown.family}", sans-serif`, fontWeight: shown.weight };

  function warmAlternative() {
    warm(variable ? staticFamily : VF_FAMILY, staticWeight);
  }

  function change(axis: keyof typeof axes, value: number) {
    setAxes((previous) => ({ ...previous, [axis]: value }));
  }

  return { ref, previewStyle, family, display, variable, values, setVariable, warmAlternative, change };
}
