import { Brain } from 'lucide-react'
import { Link } from 'react-router-dom'

/** Sidebar footer link to /memories, shared by every agent's sidebar. */
export function MemoriesLink() {
  return (
    <Link
      to="/memories"
      className="flex items-center gap-2 rounded-md px-2 py-1.5 text-sm hover:bg-sidebar-accent/60"
    >
      <Brain className="size-4 text-muted-foreground" />
      Memories
    </Link>
  )
}
