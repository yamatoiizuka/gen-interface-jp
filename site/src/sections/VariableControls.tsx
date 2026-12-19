import { useRef, type KeyboardEvent, type PointerEvent } from "react";
import type { Axes } from "../variable";

const limits = { wght: [100, 800], opsz: [14, 32] } as const;
type Axis = keyof Axes;

function clamp(axis: Axis, value: number) {
  const [min, max] = limits[axis];
  return Math.max(min, Math.min(max, Math.round(value)));
}

function position(axis: Axis, value: number) {
  const [min, max] = limits[axis];
  return `${100 * (value - min) / (max - min)}%`;
}

export function VariableControls({
  value,
  onChange,
}: {
  value: Axes;
  onChange: (axes: Axes) => void;
}) {
  const drag = useRef<{
    id: number;
    axis?: Axis;
    bounds: DOMRect;
    initial: Axes;
  } | null>(null);
  const left = position("wght", value.wght);
  const top = position("opsz", value.opsz);

  function move(event: PointerEvent<HTMLDivElement>) {
    const active = drag.current;
    if (!active || active.id !== event.pointerId) return;
    const { bounds, axis, initial } = active;
    const x = (event.clientX - bounds.left) / bounds.width;
    const y = (event.clientY - bounds.top) / bounds.height;
    const next = { ...initial };
    for (const key of ["wght", "opsz"] as const) {
      if (axis && axis !== key) continue;
      const [min, max] = limits[key];
      next[key] = clamp(key, min + (key === "wght" ? x : y) * (max - min));
    }
    onChange(next);
  }

  function start(event: PointerEvent<HTMLDivElement>) {
    if (event.button !== 0 || drag.current) return;
    const pad = event.currentTarget;
    const target = event.target as HTMLElement;
    const axis = target.closest<HTMLElement>("[data-axis]")?.dataset.axis;
    const bounds = pad.getBoundingClientRect();
    // Keep the grab point stable when pressing off-center on a handle.
    if (target.classList.contains("axis-pad__dot")) {
      const dot = target.getBoundingClientRect();
      bounds.x += event.clientX - dot.left - dot.width / 2;
      bounds.y += event.clientY - dot.top - dot.height / 2;
    }
    pad.setPointerCapture(event.pointerId);
    drag.current = {
      id: event.pointerId,
      axis: axis === "wght" || axis === "opsz" ? axis : undefined,
      bounds,
      initial: value,
    };
    move(event);
  }

  function adjust(event: KeyboardEvent, axis: Axis) {
    const [min, max] = limits[axis];
    const step = event.shiftKey ? 10 : 1;
    const target: Record<string, number> = {
      Home: min, End: max,
      ArrowLeft: value[axis] - step, ArrowRight: value[axis] + step,
      ArrowUp: value[axis] + (axis === "opsz" ? -step : step),
      ArrowDown: value[axis] + (axis === "opsz" ? step : -step),
    };
    const next = target[event.key];
    if (typeof next !== "number") return;
    event.preventDefault();
    onChange({ ...value, [axis]: clamp(axis, next) });
  }

  return (
    <div className="variable-controls">
      <div
        className="axis-pad"
        role="group"
        aria-label="Weight and optical size"
        onPointerDown={start}
        onPointerMove={move}
        onLostPointerCapture={() => { drag.current = null; }}
      >
        {(["wght", "opsz"] as const).map((axis) => (
          <div
            key={axis}
            className="axis-pad__rail"
            data-axis={axis}
            role="slider"
            tabIndex={0}
            aria-label={axis === "wght" ? "Font weight" : "Optical size"}
            aria-orientation={axis === "wght" ? "horizontal" : "vertical"}
            aria-valuemin={limits[axis][0]}
            aria-valuemax={limits[axis][1]}
            aria-valuenow={value[axis]}
            onKeyDown={(event) => adjust(event, axis)}
          >
            <span className="axis-pad__dot" style={axis === "wght" ? { left } : { top }} />
            <span className="axis-pad__label">{axis}<br />{value[axis]}</span>
          </div>
        ))}
        <span className="axis-pad__dot axis-pad__point" style={{ left, top }} />
      </div>
    </div>
  );
}
