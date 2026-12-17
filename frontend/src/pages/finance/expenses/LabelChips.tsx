import { Plus, X } from 'lucide-react'
import { type FormEvent, useId, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { ExpenseLabel } from '@/lib/api'

interface Props {
  rowName: string
  labels: ExpenseLabel[]
  allLabels: ExpenseLabel[]
  disabled: boolean
  onAdd: (name: string) => Promise<void>
  onRemove: (label: ExpenseLabel) => void
}

/** The row's labels, each removable, plus an input that picks from the list or names a new one. */
export function LabelChips({ rowName, labels, allLabels, disabled, onAdd, onRemove }: Props) {
  const [adding, setAdding] = useState(false)
  const [name, setName] = useState('')
  const listId = useId()
  const unused = allLabels.filter((label) => !labels.some((own) => own.id === label.id))

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmed = name.trim()
    if (!trimmed) {
      return
    }
    await onAdd(trimmed)
    setName('')
    setAdding(false)
  }

  return (
    <div className="flex flex-wrap items-center gap-1">
      {labels.map((label) => (
        <span
          key={label.id}
          data-no-drag
          className="inline-flex items-center gap-0.5 rounded-full border px-2 py-0.5 text-xs"
        >
          {label.name}
          <button
            type="button"
            aria-label={`Remove label ${label.name} from ${rowName}`}
            disabled={disabled}
            onClick={() => onRemove(label)}
            className="rounded-full text-muted-foreground hover:text-foreground disabled:opacity-50"
          >
            <X className="size-3" />
          </button>
        </span>
      ))}
      {adding ? (
        <form onSubmit={submit} className="flex items-center gap-1">
          <Input
            autoFocus
            list={listId}
            value={name}
            onChange={(event) => setName(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Escape') {
                setAdding(false)
                setName('')
              }
            }}
            placeholder="Label"
            aria-label={`New label for ${rowName}`}
            className="h-6 w-32 text-xs md:text-xs"
          />
          <datalist id={listId}>
            {unused.map((label) => (
              <option key={label.id} value={label.name} />
            ))}
          </datalist>
          <Button type="submit" size="xs" disabled={disabled} aria-label={`Save label for ${rowName}`}>
            Add
          </Button>
        </form>
      ) : (
        <Button
          variant="ghost"
          size="icon-xs"
          aria-label={`Add label to ${rowName}`}
          disabled={disabled}
          onClick={() => setAdding(true)}
        >
          <Plus />
        </Button>
      )}
    </div>
  )
}
