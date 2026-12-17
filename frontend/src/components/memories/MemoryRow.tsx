import { useState, type FormEvent } from 'react'

import { MemoryTag } from '@/components/memories/MemoryTag'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { memoryTagLabel } from '@/lib/agents'
import type { Memory, MemoryAgent } from '@/lib/api'
import { formatTimestamp } from '@/lib/format'

const TAGS: (MemoryAgent | null)[] = [null, 'documents', 'email', 'news', 'finance']
// Mirrors the backend's memory_max_chars; the API still has the final say.
const MAX_CHARS = 300

interface MemoryRowProps {
  memory: Memory
  busy: boolean
  onSave: (edit: { content: string; agent: MemoryAgent | null }) => Promise<boolean>
  onDelete: () => void
}

export function MemoryRow({ memory, busy, onSave, onDelete }: MemoryRowProps) {
  const [editing, setEditing] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const tag = String(form.get('agent'))
    const saved = await onSave({
      content: String(form.get('content')),
      agent: tag === '' ? null : (tag as MemoryAgent),
    })
    if (saved) {
      setEditing(false)
    }
  }

  if (editing) {
    return (
      <li className="rounded-lg border border-border bg-card p-3">
        <form className="flex flex-col gap-2" onSubmit={(event) => void submit(event)}>
          <Textarea
            name="content"
            aria-label="Memory text"
            defaultValue={memory.content}
            maxLength={MAX_CHARS}
            required
            autoFocus
          />
          <div className="flex flex-wrap items-center gap-2">
            <select
              name="agent"
              aria-label="Which assistants see it"
              defaultValue={memory.agent ?? ''}
              className="h-8 rounded-lg border border-input bg-transparent px-2 text-sm dark:bg-input/30"
            >
              {TAGS.map((tag) => (
                <option key={tag ?? 'all'} value={tag ?? ''}>
                  {memoryTagLabel(tag)}
                </option>
              ))}
            </select>
            <div className="ml-auto flex gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => {
                  setEditing(false)
                }}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={busy}>
                Save
              </Button>
            </div>
          </div>
        </form>
      </li>
    )
  }

  return (
    <li className="flex flex-col gap-2 rounded-lg border border-border bg-card p-3 sm:flex-row sm:items-start">
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <p className="text-sm whitespace-pre-wrap">{memory.content}</p>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <MemoryTag agent={memory.agent} />
          <span>{formatTimestamp(memory.updatedAt)}</span>
        </div>
      </div>
      <div className="flex shrink-0 gap-2">
        <Button
          variant="outline"
          size="sm"
          disabled={busy}
          onClick={() => {
            setEditing(true)
          }}
        >
          Edit
        </Button>
        <Button variant="outline" size="sm" disabled={busy} onClick={onDelete}>
          Delete
        </Button>
      </div>
    </li>
  )
}
