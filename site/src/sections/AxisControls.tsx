import { HAS_VARIABLE, HAS_YAKU, MIN_OPSZ } from "../config";
import type { useAxes } from "../useAxes";
import { DISPLAY, STOPS, WEIGHT_NAMES } from "../variable";
import { Slider } from "./Slider";

export function AxisControls({ controls }: { controls: ReturnType<typeof useAxes> }) {
  const { variable, setVariable, warmAlternative, values, display, change } = controls;
  const { wght, opsz, yaku } = values;
  return (
    <>
      {HAS_VARIABLE && (
        <label className="axis-toggle" onPointerEnter={warmAlternative} onFocus={warmAlternative}>
          <input
            type="checkbox"
            checked={variable}
            onChange={(event) => setVariable(event.target.checked)}
          />
          Variable
        </label>
      )}
      <Slider
        kind="wght"
        min={100}
        max={800}
        stops={STOPS.wght}
        variable={variable}
        value={wght}
        label={variable ? String(wght) : WEIGHT_NAMES[wght]}
        pillLabels={Object.values(WEIGHT_NAMES)}
        onChange={(v) => change("wght", v)}
      />
      <Slider
        kind="opsz"
        min={MIN_OPSZ}
        max={DISPLAY}
        stops={STOPS.opsz}
        variable={variable}
        value={opsz}
        label={variable ? String(opsz) : display ? "Display" : "Normal"}
        pillLabels={["Normal", "Display"]}
        onChange={(v) => change("opsz", v)}
      />
      {HAS_VARIABLE && HAS_YAKU && (
        <Slider
          kind="YAKU"
          min={50}
          max={100}
          stops={STOPS.YAKU}
          variable={variable}
          value={yaku}
          label={variable ? String(yaku) : "Gen"}
          onChange={(v) => change("yaku", v)}
        />
      )}
    </>
  );
}
