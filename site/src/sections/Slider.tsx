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

// Simplified ExtraBold a contours. Spread the three optical sizes apart
// around the baseline so the outlines remain distinct at slider scale.
function OpticalSizeIcon() {
  return (
    <svg viewBox="0 0 32 26" fill="none" strokeWidth="0.9" strokeLinejoin="round">
      <path
        stroke="currentColor"
        d="M17.8 20.9Q16 24.2 11.4 24.2C7 24.2 4.2 21.9 4.2 17.8
           C4.2 12.5 8.2 11.6 12.3 11.1Q17.6 10.6 17.6 9.2
           C17.6 6 12 6 11 9L4.8 8.1C6.8 -1.9 24.3 -1 24.3 9.3
           V23.8H17.8ZM17.6 14.2C15.6 15.2 10.6 14.6 10.6 17.8
           C10.6 21.2 17.6 20.4 17.6 16.4Z"
      />
      <path
        stroke="#00aeea"
        d="M18.8 21Q17 24.2 12.5 24.2C8.2 24.2 5.5 22 5.5 18.2
           C5.5 13.2 9.4 12.3 13.4 11.8Q18.6 11.3 18.6 10
           C18.6 7.1 13 7.1 12.3 10L6.1 9.6C7.5 0 25.3 0.4 25.3 10
           V23.8H18.8ZM18.6 14.9C16.6 15.8 11.9 15.3 11.9 18.2
           C11.9 21.3 18.6 20.6 18.6 16.8Z"
      />
      <path
        stroke="#f54b21"
        d="M19.8 21.2Q18.1 24.2 13.6 24.2C9.4 24.2 6.8 22.2 6.8 18.6
           C6.8 13.9 10.6 13 14.5 12.5Q19.6 12 19.6 10.8
           C19.6 8.2 14 8.2 13.6 11H7.4C8.3 1.9 26.3 1.8 26.3 10.7
           V23.8H19.8ZM19.6 15.6C17.6 16.4 13.2 16 13.2 18.6
           C13.2 21.4 19.6 20.8 19.6 17.2Z"
      />
    </svg>
  )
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
            <OpticalSizeIcon />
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
