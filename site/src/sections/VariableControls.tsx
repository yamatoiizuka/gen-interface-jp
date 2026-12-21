import { HAS_YAKU, MIN_OPSZ } from "../config";
import { DEFAULT_AXES, type Axes } from "../variable";
import { Slider } from "./Slider";

export function YakuSlider({ value, onChange }: {
  value: number;
  onChange: (value: number) => void;
}) {
  if (!HAS_YAKU) return null;
  const label = value === DEFAULT_AXES.yaku ? "Gen" : String(value);
  return (
    <Slider
      kind="yaku"
      min={50}
      max={100}
      value={value}
      label={label}
      pillLabels={["100", "Gen"]}
      onChange={onChange}
    />
  );
}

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
        min={MIN_OPSZ}
        max={32}
        value={value.opsz}
        label={String(value.opsz)}
        pillLabels={["32"]}
        onChange={(opsz) => onChange({ ...value, opsz })}
      />
      <YakuSlider value={value.yaku} onChange={(yaku) => onChange({ ...value, yaku })} />
    </div>
  );
}
