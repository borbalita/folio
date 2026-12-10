import { ChevronLeft } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { MemoryRow } from '@/components/memories/MemoryRow'
import { ThemeToggle } from '@/components/ThemeToggle'
import { api, type Memory, type MemoryAgent } from '@/lib/api'
import { describeApiErrorDetail } from '@/lib/http'

type State = { memories: Memory[] } | { error: string } | null

function newestFirst(memories: Memory[]): Memory[] {
  return [...memories].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
}

export function MemoriesPage() {
  const [state, setState] = useState<State>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    api
      .listMemories()
      .then((memories) => {
        if (!cancelled) {
          setState({ memories: newestFirst(memories) })
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled) {
          setState({ error: describeApiErrorDetail(caught) })
        }
      })
    return () => {
      cancelled = true
    }
  }, [])

  function replaceList(change: (memories: Memory[]) => Memory[]) {
    setState((current) =>
      current && 'memories' in current ? { memories: newestFirst(change(current.memories)) } : current,
    )
  }

  async function save(id: string, edit: { content: string; agent: MemoryAgent | null }) {
    setBusyId(id)
    setActionError(null)
    try {
      const updated = await api.updateMemory(id, edit)
      replaceList((memories) => memories.map((memory) => (memory.id === id ? updated : memory)))
      return true
    } catch (caught: unknown) {
      setActionError(describeApiErrorDetail(caught))
      return false
    } finally {
      setBusyId(null)
    }
  }

  async function remove(id: string) {
    setBusyId(id)
    setActionError(null)
    try {
      await api.deleteMemory(id)
      replaceList((memories) => memories.filter((memory) => memory.id !== id))
    } catch (caught: unknown) {
      setActionError(describeApiErrorDetail(caught))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex items-center justify-between px-4 py-3 sm:px-6">
        <Link
          to="/"
          aria-label="Back to all assistants"
          className="group flex items-center gap-2 rounded-md p-1 outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <ChevronLeft className="size-4 text-muted-foreground group-hover:text-foreground" />
          <span className="text-sm font-semibold">All assistants</span>
        </Link>
        <ThemeToggle />
      </header>
      <main className="mx-auto flex w-full max-w-2xl flex-col gap-4 px-4 pt-4 pb-16 sm:px-6">
        <div className="flex flex-col gap-1">
          <h1 className="font-heading text-2xl font-semibold tracking-tight">Memories</h1>
          <p className="text-sm text-muted-foreground">
            What the assistants keep from one chat to the next. "All" reaches every assistant.
          </p>
        </div>
        {state === null ? <p className="text-sm text-muted-foreground">Loading memories…</p> : null}
        {state && 'error' in state ? <p className="text-sm text-destructive">{state.error}</p> : null}
        {actionError ? <p className="text-sm text-destructive">{actionError}</p> : null}
        {state && 'memories' in state && state.memories.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            Tell any assistant 'remember that …'
          </p>
        ) : null}
        {state && 'memories' in state && state.memories.length > 0 ? (
          <ul className="flex flex-col gap-2">
            {state.memories.map((memory) => (
              <MemoryRow
                key={memory.id}
                memory={memory}
                busy={busyId === memory.id}
                onSave={(edit) => save(memory.id, edit)}
                onDelete={() => void remove(memory.id)}
              />
            ))}
          </ul>
        ) : null}
      </main>
    </div>
  )
}
