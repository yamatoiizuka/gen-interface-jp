import { memo, useLayoutEffect, useRef, useState } from "react";
import type { FontMode } from "../useAxes";
import { nearest } from "../variable";

type Props = {
  kind: "size" | "wght" | "opsz" | "pnwd";
  value: number;
  min: number;
  max: number;
  stops?: number[];
  mode?: FontMode;
  onChange: (value: number) => void;
  label: string;
  pillLabels?: string[];
};

// Keep the Normal → Display cruising speed and spend a little longer stopping.
const MS_PER_PERCENT = 320 / 75;
const EXTRA_STOP_MS = 60;

function slideThumb(thumb: HTMLSpanElement, from: number, to: number) {
  const distance = Math.abs(to - from);
  // Ease over the last 6% of the track, keeping a linear start even for short snaps.
  const easeDistance = Math.min(6, distance * 0.6);
  const cruiseMs = (distance - easeDistance) * MS_PER_PERCENT;
  const easeMs = easeDistance * MS_PER_PERCENT + EXTRA_STOP_MS;
  const duration = cruiseMs + easeMs;
  // Match the curve's initial slope to the incoming speed, then ease to rest.
  const x = 0.5 * easeDistance * MS_PER_PERCENT / easeMs;
  return thumb.animate([
    { left: `${from}%` },
    {
      left: `${to - Math.sign(to - from) * easeDistance}%`,
      offset: cruiseMs / duration,
      easing: `cubic-bezier(${x}, 0.5, 0.5, 1)`,
    },
    { left: `${to}%` },
  ], duration);
}

function useThumbMotion(mode: FontMode | undefined, position: number, dragging: boolean) {
  const thumb = useRef<HTMLSpanElement>(null);
  const last = useRef<{
    mode?: FontMode;
    position: number;
    animation?: Animation;
  }>({ mode, position });

  useLayoutEffect(() => {
    const node = thumb.current!;
    const { mode: previousMode, position: previous, animation } = last.current;
    // On a second selection, resume from the visible position even during easing.
    let start = previous;
    if (animation?.effect?.getComputedTiming().progress != null) {
      const width = node.parentElement!.getBoundingClientRect().width;
      if (width) start = 100 * parseFloat(getComputedStyle(node).left) / width;
    }
    animation?.cancel();
    last.current = { mode, position };
    if (dragging || mode === previousMode || start === position ||
        matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    last.current.animation = slideThumb(node, start, position);
  }, [mode, position, dragging]);

  return thumb;
}

// Reach past each midpoint so adjacent ellipses meet before they flatten.
const Points = memo(function Points({ min, max, stops, variable }: {
  min: number; max: number; stops: number[]; variable: boolean;
}) {
  const percent = (value: number) => 100 * (value - min) / (max - min);
  return stops.map((stop, i) => {
    const toward = (neighbor: number) => stop + (neighbor - stop) * 0.6;
    const start = i === 0 ? min : toward(stops[i - 1]);
    const end = i === stops.length - 1 ? max : toward(stops[i + 1]);
    return (
      <span
        key={stop}
        className="slider__point"
        style={{
          left: `${percent(variable ? start : stop)}%`,
          right: `${100 - percent(variable ? end : stop)}%`,
        }}
      />
    );
  });
});

export function Slider({
  kind, value, min, max, stops, mode, onChange, label, pillLabels = [],
}: Props) {
  const { name, hint } = {
    size: { name: "size", hint: "Font size" },
    wght: { name: "Weight", hint: "Weight (wght)" },
    opsz: {
      name: "Optical Size",
      hint: mode === "variable"
        ? "Optical Size (opsz) · Micro → Normal → Display"
        : "Optical Size (opsz) · Normal → Display",
    },
    pnwd: { name: "Punctuation Width", hint: "Punctuation Width (PNWD)" },
  }[kind];
  const [isDragging, setIsDragging] = useState(false);
  const variable = mode === "variable";
  const activeStops = variable ? undefined : stops;
  const fixed = activeStops?.length === 1;
  const position = 100 * (value - min) / (max - min);
  const thumb = useThumbMotion(mode, position, isDragging);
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
      <span className="slider__name" title={hint} aria-hidden="true">
        {name}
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
        aria-label={kind === "size" ? hint : name}
        aria-disabled={fixed}
        onKeyDown={fixed ? undefined : handleKey}
        tabIndex={fixed ? -1 : 0}
      >
        {stops && <Points min={min} max={max} stops={stops} variable={variable} />}
        <span ref={thumb} className="slider__thumb" style={{ left: `${position}%` }} />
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
