import { useState } from 'react'

/**
 * Selected row ids plus the anchor for Shift-click ranges, over the rows in display order.
 * A new `resetKey` (month, tab or filters) clears the selection. Ids that are no longer
 * shown, for example after a refetch, drop out of it.
 */
export function useRowSelection(order: string[], resetKey: string) {
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [anchor, setAnchor] = useState<string | null>(null)
  const [key, setKey] = useState(resetKey)

  // Adjusting state during render, so a stale selection never reaches the screen.
  if (key !== resetKey) {
    setKey(resetKey)
    setSelected(new Set())
    setAnchor(null)
  } else if ([...selected].some((id) => !order.includes(id))) {
    setSelected(new Set([...selected].filter((id) => order.includes(id))))
  }

  function toggle(id: string, checked: boolean, range: boolean) {
    const from = anchor === null ? -1 : order.indexOf(anchor)
    const to = order.indexOf(id)
    const ids = range && from !== -1 ? order.slice(Math.min(from, to), Math.max(from, to) + 1) : [id]
    const next = new Set(selected)
    for (const each of ids) {
      if (checked) {
        next.add(each)
      } else {
        next.delete(each)
      }
    }
    setSelected(next)
    setAnchor(id)
  }

  function toggleAll(checked: boolean) {
    setSelected(checked ? new Set(order) : new Set())
    setAnchor(null)
  }

  function clear() {
    setSelected(new Set())
    setAnchor(null)
  }

  return { selected, setSelected, toggle, toggleAll, clear }
}
