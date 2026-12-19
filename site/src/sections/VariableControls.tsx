import type { Axes } from "../variable";
import { Slider } from "./Slider";

export function VariableControls({
  value,
  onChange,
}: {
  value: Axes;
  onChange: (axes: Axes) => void;
}) {
  return (
    <div className="variable-controls">
      <Slider
        kind="weight"
        opsz={value.opsz}
        variable
        min={100}
        max={800}
        value={value.wght}
        label={String(value.wght)}
        pillLabels={["800"]}
        onChange={(wght) => onChange({ ...value, wght })}
      />
      <Slider
        kind="opsz"
        weight={value.wght}
        variable
        min={14}
        max={32}
        value={value.opsz}
        label={String(value.opsz)}
        pillLabels={["32"]}
        onChange={(opsz) => onChange({ ...value, opsz })}
      />
    </div>
  );
}
