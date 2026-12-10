import type { Expense } from '@/lib/api'
import { SOURCE_LABELS } from '@/lib/expenses'

interface Props {
  expense: Expense
  tripName: string | undefined
}

export function SourceBadge({ expense, tripName }: Props) {
  const source = expense.categorySource
  const text =
    source === 'trip' && tripName ? `Trip: ${tripName}` : source ? SOURCE_LABELS[source] : null
  return (
    <span className="flex flex-wrap gap-1">
      {text ? (
        <span
          className={`rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ${
            source === 'owner' ? 'bg-primary/10 text-primary' : 'bg-muted text-muted-foreground'
          }`}
        >
          {text}
        </span>
      ) : null}
      {expense.needsReview || expense.category === null ? (
        <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-xs font-medium whitespace-nowrap text-amber-700 dark:text-amber-400">
          Needs review
        </span>
      ) : null}
    </span>
  )
}
