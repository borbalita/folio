import { type FormEvent, useId, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { CategoryKey, Expense, ExpenseLabel } from '@/lib/api'
import { CATEGORIES, CATEGORY_KEYS } from '@/lib/expenses'

interface Props {
  rows: Expense[]
  allLabels: ExpenseLabel[]
  busy: boolean
  onCategory: (category: CategoryKey) => void
  onAddLabel: (name: string) => Promise<void>
  onRemoveLabel: (labelId: string) => void
  onClear: () => void
}

const SELECT_CLASS =
  'h-7 rounded-md border border-input bg-transparent px-1.5 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50 dark:bg-input/30'

/** Actions on every selected row at once: set category, add label, remove label, clear. */
export function BulkBar({ rows, allLabels, busy, onCategory, onAddLabel, onRemoveLabel, onClear }: Props) {
  const [name, setName] = useState('')
  const listId = useId()
  const present = new Map(rows.flatMap((row) => row.labels).map((label) => [label.id, label]))

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmed = name.trim()
    if (!trimmed) {
      return
    }
    await onAddLabel(trimmed)
    setName('')
  }

  return (
    <div className="fixed inset-x-4 bottom-4 z-20 mx-auto flex max-w-3xl flex-wrap items-center gap-2 rounded-lg border bg-background p-2 text-sm shadow-lg">
      <span className="font-medium">{rows.length} selected</span>
      <select
        aria-label="Set category for selected"
        value=""
        disabled={busy}
        onChange={(event) => onCategory(event.target.value as CategoryKey)}
        className={SELECT_CLASS}
      >
        <option value="" disabled>
          Set category…
        </option>
        {CATEGORY_KEYS.map((key) => (
          <option key={key} value={key}>
            {CATEGORIES[key]}
          </option>
        ))}
      </select>
      <form onSubmit={submit} className="flex items-center gap-1">
        <Input
          list={listId}
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="Add label…"
          aria-label="Add label to selected"
          className="h-7 w-32 text-xs md:text-xs"
        />
        <datalist id={listId}>
          {allLabels.map((label) => (
            <option key={label.id} value={label.name} />
          ))}
        </datalist>
        <Button type="submit" size="xs" disabled={busy || !name.trim()}>
          Add
        </Button>
      </form>
      <select
        aria-label="Remove label from selected"
        value=""
        disabled={busy || present.size === 0}
        onChange={(event) => onRemoveLabel(event.target.value)}
        className={SELECT_CLASS}
      >
        <option value="" disabled>
          Remove label…
        </option>
        {[...present.values()].map((label) => (
          <option key={label.id} value={label.id}>
            {label.name}
          </option>
        ))}
      </select>
      <Button variant="ghost" size="xs" aria-label="Clear selection" onClick={onClear}>
        Clear
      </Button>
    </div>
  )
}
