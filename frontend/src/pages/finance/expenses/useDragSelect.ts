import { type PointerEvent, useRef, useState } from 'react'

/** Presses on these keep their normal behavior and never start a box. */
const INTERACTIVE =
  'input, select, textarea, button, a, label, form, [role="checkbox"], [contenteditable], [data-no-drag]'

/** Movement below this many pixels is a click, not a drag. */
const THRESHOLD = 4

export interface Box {
  left: number
  top: number
  width: number
  height: number
}

interface Drag {
  pointerId: number
  /** Page coordinates, so scrolling during the drag keeps the start in place. */
  startX: number
  startY: number
  additive: boolean
  base: Set<string>
  started: boolean
}

function overlaps(a: DOMRect, left: number, top: number, right: number, bottom: number): boolean {
  return a.left <= right && a.right >= left && a.top <= bottom && a.bottom >= top
}

/**
 * Box selection over the rows (`tr[data-row-id]`) inside the element the handlers go on.
 * That element must be `position: relative`, since the box is placed inside it.
 */
export function useDragSelect(selected: Set<string>, onChange: (next: Set<string>) => void) {
  const drag = useRef<Drag | null>(null)
  const [box, setBox] = useState<Box | null>(null)

  function onPointerDown(event: PointerEvent<HTMLElement>) {
    const target = event.target as Element
    if (
      event.button !== 0 ||
      event.pointerType === 'touch' ||
      !target.closest('tbody') ||
      target.closest(INTERACTIVE)
    ) {
      return
    }
    event.currentTarget.setPointerCapture(event.pointerId)
    drag.current = {
      pointerId: event.pointerId,
      startX: event.clientX + window.scrollX,
      startY: event.clientY + window.scrollY,
      additive: event.ctrlKey || event.metaKey,
      base: selected,
      started: false,
    }
  }

  function onPointerMove(event: PointerEvent<HTMLElement>) {
    const current = drag.current
    if (!current || current.pointerId !== event.pointerId) {
      return
    }
    const startX = current.startX - window.scrollX
    const startY = current.startY - window.scrollY
    if (
      !current.started &&
      Math.abs(event.clientX - startX) < THRESHOLD &&
      Math.abs(event.clientY - startY) < THRESHOLD
    ) {
      return
    }
    if (!current.started) {
      current.started = true
      window.getSelection()?.removeAllRanges()
    }
    const left = Math.min(startX, event.clientX)
    const top = Math.min(startY, event.clientY)
    const right = Math.max(startX, event.clientX)
    const bottom = Math.max(startY, event.clientY)

    const container = event.currentTarget
    const frame = container.getBoundingClientRect()
    setBox({ left: left - frame.left, top: top - frame.top, width: right - left, height: bottom - top })

    const next = new Set(current.additive ? current.base : [])
    container.querySelectorAll<HTMLElement>('tr[data-row-id]').forEach((row) => {
      if (overlaps(row.getBoundingClientRect(), left, top, right, bottom)) {
        next.add(row.dataset.rowId as string)
      }
    })
    onChange(next)
  }

  function onPointerEnd(event: PointerEvent<HTMLElement>) {
    if (drag.current?.pointerId !== event.pointerId) {
      return
    }
    drag.current = null
    setBox(null)
  }

  return {
    box,
    handlers: {
      onPointerDown,
      onPointerMove,
      onPointerUp: onPointerEnd,
      onPointerCancel: onPointerEnd,
    },
  }
}
