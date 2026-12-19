import { useRef, useState } from 'react'

type Props = {
  kind: 'size' | 'weight' | 'opsz'
  value: number
  min: number
  max: number
  step?: number
  onChange: (v: number) => void
  label: string
  /** All possible label strings the pill can show. Rendered as a stacked
   *  grid with non-active entries kept in flow (visibility: hidden), so the
   *  pill's width reflects the widest label and the slider track doesn't
   *  jump as the value changes (e.g. "Thin" → "ExtraLight"). */
  pillLabels?: string[]
}

export function Slider({
  kind,
  value,
  min,
  max,
  step = 1,
  onChange,
  label,
  pillLabels,
}: Props) {
  const axisLabel = {
    size: 'Font size',
    weight: 'Font weight',
    opsz: 'Optical size',
  }[kind]
  const trackRef = useRef<HTMLSpanElement>(null)
  /* Tracked so CSS can keep "control-hover" styling active for the whole
     drag, even when the pointer leaves the slider. preventDefault() on
     pointerdown breaks :active reliability across browsers, so we drive
     this from React instead. */
  const [isDragging, setIsDragging] = useState(false)

  const updateFromX = (clientX: number) => {
    const el = trackRef.current
    if (!el) return
    const rect = el.getBoundingClientRect()
    const ratio = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width))
    const raw = min + ratio * (max - min)
    const snapped = min + Math.round((raw - min) / step) * step
    onChange(Math.max(min, Math.min(max, snapped)))
  }

  const handlePointerDown = (e: React.PointerEvent<HTMLSpanElement>) => {
    e.preventDefault()
    setIsDragging(true)
    updateFromX(e.clientX)
    const move = (ev: PointerEvent) => updateFromX(ev.clientX)
    const up = () => {
      setIsDragging(false)
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', up)
      window.removeEventListener('pointercancel', up)
    }
    window.addEventListener('pointermove', move)
    window.addEventListener('pointerup', up)
    window.addEventListener('pointercancel', up)
  }

  const ratio = (value - min) / (max - min)

  return (
    <div className={`slider${isDragging ? ' slider--dragging' : ''}`}>
      <div className="slider__main">
        <span
          className={`slider__icon slider__icon--${kind}`}
          title={kind === 'opsz' ? 'Optical size (opsz) · Normal → Display' : axisLabel}
          aria-hidden="true"
        >
          {kind === 'opsz' ? (
            <svg
              viewBox="0 0 32 21"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.65"
            >
              <path d="M12.8 5.5 C11.6 4 10 3.3 8 3.3 C3.9 3.3 1.3 6.3 1.3 10.7 S3.9 18.1 8 18.1 C10 18.1 11.6 17.4 12.8 15.9" />
              <path d="M30.7 8.9 C30.1 5.3 27.9 3.3 24.6 3.3 C20.5 3.3 17.9 6.3 17.9 10.7 S20.5 18.1 24.6 18.1 C27.9 18.1 30.1 16.1 30.7 12.5" />
            </svg>
          ) : (
            <>
              <span className="slider__icon-a slider__icon-a-large">A</span>
              <span className="slider__icon-a slider__icon-a-small">A</span>
            </>
          )}
        </span>
        <span
          className="slider__track"
          ref={trackRef}
          onPointerDown={handlePointerDown}
          role="slider"
          aria-valuemin={min}
          aria-valuemax={max}
          aria-valuenow={value}
          aria-valuetext={label}
          aria-label={axisLabel}
          onKeyDown={(event) => {
            const target: Record<string, number> = {
              Home: min, End: max,
              ArrowLeft: value - step, ArrowDown: value - step,
              ArrowRight: value + step, ArrowUp: value + step,
            }
            const next = target[event.key]
            if (typeof next !== 'number') return
            event.preventDefault()
            onChange(Math.max(min, Math.min(max, next)))
          }}
          tabIndex={0}
        >
          <hr className="slider__line" />
          <span
            className="slider__thumb"
            style={{ left: `calc(${ratio * 100}% - var(--slider-thumb-half, 0.4375rem))` }}
          />
        </span>
      </div>
      <span className="slider__pill">
        {(() => {
          // Always include the active label so it can render visibly even if
          // the caller passed only a "widest possible" sample list.
          const labels = pillLabels
            ? pillLabels.includes(label)
              ? pillLabels
              : [...pillLabels, label]
            : [label]
          return labels.map((l) => (
            <span
              key={l}
              className={`slider__pill-text${l === label ? ' is-active' : ''}`}
            >
              {l}
            </span>
          ))
        })()}
      </span>
    </div>
  )
}
