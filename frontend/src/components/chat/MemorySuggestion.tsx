import { Brain } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { MemoryTag } from '@/components/memories/MemoryTag'
import { Button } from '@/components/ui/button'
import { api } from '@/lib/api'
import type { MemorySuggestionData } from '@/lib/chat-messages'
import { describeApiErrorDetail } from '@/lib/http'

type State = 'open' | 'saving' | 'saved' | 'dismissed'

export function MemorySuggestion({ suggestion }: { suggestion: MemorySuggestionData }) {
  const [state, setState] = useState<State>('open')
  const [error, setError] = useState<string | null>(null)

  if (state === 'dismissed') {
    return null
  }

  async function save() {
    setState('saving')
    setError(null)
    try {
      await api.createMemory(suggestion.content, suggestion.agent)
      setState('saved')
    } catch (caught: unknown) {
      setError(describeApiErrorDetail(caught))
      setState('open')
    }
  }

  return (
    <div className="flex flex-col gap-2 rounded-lg border border-border bg-card p-3 text-sm text-card-foreground">
      <div className="flex items-center justify-between gap-2">
        <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
          <Brain className="size-3.5" />
          Remember this?
        </span>
        <MemoryTag agent={suggestion.agent} />
      </div>
      <p className="whitespace-pre-wrap">{suggestion.content}</p>
      {state === 'saved' ? (
        <Link to="/memories" className="text-xs text-muted-foreground hover:underline">
          Saved
        </Link>
      ) : (
        <div className="flex gap-2">
          <Button size="sm" disabled={state === 'saving'} onClick={() => void save()}>
            Save
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={state === 'saving'}
            onClick={() => {
              setState('dismissed')
            }}
          >
            Dismiss
          </Button>
        </div>
      )}
      {error ? <p className="text-xs text-destructive">{error}</p> : null}
    </div>
  )
}
