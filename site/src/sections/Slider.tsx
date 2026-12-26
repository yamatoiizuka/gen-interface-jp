import { memo, useState } from "react";
import { nearest } from "../variable";

type Props = {
  kind: "size" | "wght" | "opsz" | "YAKU";
  value: number;
  min: number;
  max: number;
  stops?: number[];
  variable?: boolean;
  onChange: (value: number) => void;
  label: string;
  pillLabels?: string[];
};

const POINT_COUNT = 144;

// Each point travels between its nearest static stop and its own slot on the line.
const Points = memo(function Points({ min, max, stops, variable }: {
  min: number; max: number; stops: number[]; variable: boolean;
}) {
  return Array.from({ length: POINT_COUNT }, (_, i) => {
    const ratio = (i + 0.5) / POINT_COUNT;
    const home = nearest(stops, min + ratio * (max - min));
    const position = variable ? ratio : (home - min) / (max - min);
    return <span key={i} className="slider__point" style={{ left: `${position * 100}%` }} />;
  });
});

export function Slider({
  kind, value, min, max, stops, variable = false, onChange, label, pillLabels = [],
}: Props) {
  const axisLabel = {
    size: "Font size",
    YAKU: "Punctuation width (YAKU)",
    wght: "Font weight",
    opsz: "Optical size",
  }[kind];
  const opticalHint = min < 14
    ? "Optical size (opsz) · Micro → Normal → Display"
    : "Optical size (opsz) · Normal → Display";
  const [isDragging, setIsDragging] = useState(false);
  const activeStops = variable ? undefined : stops;
  const fixed = activeStops?.length === 1;
  const ratio = (value - min) / (max - min);
  const labels = pillLabels.includes(label) ? pillLabels : [...pillLabels, label];

  function update(event: React.PointerEvent<HTMLSpanElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    const fraction = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
    const raw = min + fraction * (max - min);
    onChange(activeStops ? nearest(activeStops, raw) : Math.round(raw));
  }

  function handleKey(event: React.KeyboardEvent<HTMLSpanElement>) {
    const index = activeStops ? activeStops.indexOf(value) : value;
    const first = activeStops ? 0 : min;
    const last = activeStops ? activeStops.length - 1 : max;
    const targets: Record<string, number> = {
      Home: first, End: last,
      ArrowLeft: index - 1, ArrowDown: index - 1,
      ArrowRight: index + 1, ArrowUp: index + 1,
    };
    const target = targets[event.key];
    if (typeof target !== "number") return;
    event.preventDefault();
    const next = Math.max(first, Math.min(last, target));
    if (next !== index) onChange(activeStops ? activeStops[next] : next);
  }

  return (
    <div
      className={`slider${activeStops ? " slider--static" : ""}${isDragging ? " slider--dragging" : ""}`}
      data-axis={kind}
    >
      <span className="slider__name" title={kind === "opsz" ? opticalHint : axisLabel} aria-hidden="true">
        {kind}
      </span>
      <span
        className="slider__track"
        onPointerDown={(event) => {
          if (fixed) return;
          event.preventDefault();
          event.currentTarget.setPointerCapture(event.pointerId);
          setIsDragging(true);
          update(event);
        }}
        onPointerMove={(event) => {
          if (!fixed && event.currentTarget.hasPointerCapture(event.pointerId)) update(event);
        }}
        onLostPointerCapture={() => setIsDragging(false)}
        role="slider"
        aria-valuemin={activeStops?.[0] ?? min}
        aria-valuemax={activeStops?.at(-1) ?? max}
        aria-valuenow={value}
        aria-valuetext={label}
        aria-label={axisLabel}
        aria-disabled={fixed}
        onKeyDown={handleKey}
        tabIndex={0}
      >
        {stops && <Points min={min} max={max} stops={stops} variable={variable} />}
        <span className="slider__thumb" style={{ left: `${ratio * 100}%` }} />
      </span>
      <span className="slider__pill">
        {labels.map((text) => (
          <span key={text} className={`slider__pill-text${text === label ? " is-active" : ""}`}>
            {text}
          </span>
        ))}
      </span>
    </div>
  );
}
