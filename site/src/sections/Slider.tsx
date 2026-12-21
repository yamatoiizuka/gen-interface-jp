import { useRef, useState } from 'react'
import { variableStyle } from '../variable'

type AxisProps =
  | { kind: 'size' }
  | { kind: 'yaku' }
  | { kind: 'weight'; opsz: number; variable: boolean }
  | { kind: 'opsz'; weight: number; variable: boolean }

type Props = AxisProps & {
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

// Fade each axis glyph from the accent color to #d4d4d4 as the slider moves away.
function axisGlyphColor(distance: number) {
  return `color-mix(in srgb, var(--color-accent), #d4d4d4 ${distance * 100}%)`
}

// Each pair shows its own endpoints at the other axis's current value.
function iconStyle(props: Props, endpoint: number, distance: number) {
  if (props.kind === 'size') return
  if (props.kind === 'yaku') return { color: axisGlyphColor(distance) }
  const wght = props.kind === 'weight' ? endpoint : props.weight
  const opsz = props.kind === 'opsz' ? endpoint : props.opsz
  const font = props.variable
    ? variableStyle({ wght, opsz })
    : {
        fontWeight: wght,
        fontFamily: opsz === 32 ? '"Gen Interface JP Display", sans-serif' : '"Gen Interface JP", sans-serif',
      }
  return { ...font, color: axisGlyphColor(distance) }
}

export function Slider(props: Props) {
  const { kind, value, min, max, step = 1, onChange, label, pillLabels } = props
  const axisLabel = {
    size: 'Font size',
    yaku: 'Punctuation width (YAKU)',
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

  const opticalHint = min < 14
    ? 'Optical size (opsz) · Micro → Normal → Display'
    : 'Optical size (opsz) · Normal → Display'
  const glyph = { size: 'A', weight: 'a', opsz: 'c', yaku: '「' }[kind]
  const ratio = (value - min) / (max - min)

  return (
    <div className={`slider${isDragging ? ' slider--dragging' : ''}`}>
      <div className="slider__main">
        <span
          className={`slider__icon slider__icon--${kind}`}
          title={kind === 'opsz' ? opticalHint : axisLabel}
          aria-hidden="true"
        >
          <span
            className={kind === 'size' ? 'slider__icon-a slider__icon-a-large' : undefined}
            style={iconStyle(props, min, ratio)}
          >
            {glyph}
          </span>
          <span
            className={kind === 'size' ? 'slider__icon-a slider__icon-a-small' : undefined}
            style={iconStyle(props, max, 1 - ratio)}
          >
            {kind === 'yaku' ? '」' : glyph}
          </span>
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
