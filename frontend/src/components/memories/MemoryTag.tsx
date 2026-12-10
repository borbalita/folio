import { memoryTagLabel } from '@/lib/agents'
import type { MemoryAgent } from '@/lib/api'

export function MemoryTag({ agent }: { agent: MemoryAgent | null }) {
  return (
    <span className="shrink-0 rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground">
      {memoryTagLabel(agent)}
    </span>
  )
}
