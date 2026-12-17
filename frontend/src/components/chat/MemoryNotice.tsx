import { Brain } from 'lucide-react'
import { Link } from 'react-router-dom'

import type { MemoryChangeData } from '@/lib/chat-messages'

const LABELS: Record<MemoryChangeData['action'], string> = {
  saved: 'Saved to memory',
  updated: 'Updated memory',
  removed: 'Removed from memory',
}

export function MemoryNotice({ change }: { change: MemoryChangeData }) {
  return (
    <Link
      to="/memories"
      className="flex items-start gap-1.5 text-xs text-muted-foreground hover:text-foreground hover:underline"
    >
      <Brain className="mt-0.5 size-3.5 shrink-0" />
      <span>
        {LABELS[change.action]}: {change.content}
      </span>
    </Link>
  )
}
