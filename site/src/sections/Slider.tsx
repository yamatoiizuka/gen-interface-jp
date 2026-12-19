import { useId, useRef, useState } from 'react'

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

// ExtraBold a from Normal and Display, sharing the same origin and UPM.
// Paint only the intersection white so the two optical sizes show in red and blue.
function OpticalSizeIcon() {
  const id = useId()
  return (
    <svg viewBox="-220 -1200 1600 1300">
      <g transform="scale(1 -1)" fill="#00f">
        <path
          id={`${id}-normal`}
          fill="#f00"
          d="M431 -20Q324 -20 240.5 16.5Q157 53 109.5 126.5Q62 200 62 311Q62 404 95 467.5
             Q128 531 186 570.5Q244 610 319.5 631Q395 652 479 659Q575 668 633.5 677
             Q692 686 719 705Q746 724 746 758V763Q746 804 727.5 832.5Q709 861 673.5 876
             Q638 891 588 891Q537 891 498.5 876Q460 861 435 834Q410 807 400 772L94 814
             Q118 910 183 981.5Q248 1053 351.5 1092.5Q455 1132 591 1132Q691 1132 780 1108.5
             Q869 1085 937 1037.5Q1005 990 1043.5 920Q1082 850 1082 757V0H765V156H756
             Q726 100 680 61Q634 22 572 1Q510 -20 431 -20ZM532 206Q594 206 642.5 230.5
             Q691 255 720 298.5Q749 342 749 398V509Q734 501 710.5 493.5Q687 486 658.5 480
             Q630 474 601.5 470Q573 466 549 462Q496 455 458.5 437.5Q421 420 401.5 392.5
             Q382 365 382 325Q382 286 401.5 259.5Q421 233 454.5 219.5Q488 206 532 206Z"
        />
        <path
          id={`${id}-display`}
          d="M421 -18Q316 -18 234 16.5Q152 51 105.5 121Q59 191 59 296Q59 385 91.5 445
             Q124 505 180.5 542.5Q237 580 311.5 599.5Q386 619 469 626Q564 635 621 644.5
             Q678 654 703 671.5Q728 689 728 721V727Q728 760 709.5 785Q691 810 656.5 824.5
             Q622 839 574 839Q525 839 488.5 824Q452 809 430.5 781.5Q409 754 405 716H96
             Q104 829 162.5 910.5Q221 992 327.5 1035.5Q434 1079 586 1079Q699 1079 787 1054.5
             Q875 1030 935 982.5Q995 935 1026 867Q1057 799 1057 712V0H732V149H728
             Q698 93 655.5 56Q613 19 555 0.5Q497 -18 421 -18ZM520 202Q581 202 628.5 225
             Q676 248 703.5 288Q731 328 731 382V480Q717 474 697.5 468Q678 462 653.5 456.5
             Q629 451 599.5 446Q570 441 537 435Q490 428 453 412.5Q416 397 395 371.5
             Q374 346 374 310Q374 276 392.5 252Q411 228 443.5 215Q476 202 520 202Z"
        />
        <clipPath id={`${id}-clip`}>
          <use href={`#${id}-normal`} />
        </clipPath>
        <use href={`#${id}-display`} clipPath={`url(#${id}-clip)`} fill="#fff" />
      </g>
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
