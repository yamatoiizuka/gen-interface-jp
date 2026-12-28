import { HAS_VARIABLE, HAS_PNWD, MIN_OPSZ } from "../config";
import type { useAxes } from "../useAxes";
import { DISPLAY, STOPS, WEIGHT_NAMES } from "../variable";
import { Slider } from "./Slider";

const MODES = ([
  { value: "normal", label: "Normal" },
  { value: "display", label: "Display" },
  { value: "variable", label: "Variable" },
] as const).filter(({ value }) => value !== "variable" || HAS_VARIABLE);

type Props = {
  section: string;
  controls: ReturnType<typeof useAxes>;
};

export function AxisControls({ section, controls }: Props) {
  const { mode, setMode, warmMode, variable, values, display, change } = controls;
  const { wght, opsz, pnwd } = values;
  return (
    <div className="axis-controls">
      <div className="axis-modes" role="radiogroup" aria-label={section}>
        {MODES.map(({ value, label }) => (
          <label key={value} className="radio" onPointerEnter={() => warmMode(value)}>
            <input
              className="radio__circle"
              type="radio"
              name={section}
              value={value}
              checked={mode === value}
              onFocus={() => warmMode(value)}
              onChange={() => setMode(value)}
            />
            {label}
          </label>
        ))}
      </div>
      <Slider
        kind="wght"
        min={100}
        max={800}
        stops={STOPS.wght}
        mode={mode}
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
        mode={mode}
        value={opsz}
        label={variable ? String(opsz) : display ? "Display" : "Normal"}
        pillLabels={["Normal", "Display"]}
        onChange={(v) => change("opsz", v)}
      />
      {HAS_VARIABLE && HAS_PNWD && (
        <Slider
          kind="pnwd"
          min={50}
          max={100}
          stops={STOPS.PNWD}
          mode={mode}
          value={pnwd}
          label={String(pnwd)}
          onChange={(v) => change("pnwd", v)}
        />
      )}
    </div>
  );
}
