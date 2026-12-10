import { useEffect, useState } from 'react'

import { api, type Expense, type TripWithSpend } from '@/lib/api'
import { formatMoney } from '@/lib/expenses'
import { formatIsoDay } from '@/lib/format'
import { describeApiError } from '@/lib/http'
import { cn } from '@/lib/utils'

export function TripSpend({ trip }: { trip: TripWithSpend }) {
  const spent = Number(trip.spent)
  const budget = trip.budget === null ? null : Number(trip.budget)
  const over = budget !== null && spent > budget

  return (
    <div className="mt-1 flex flex-col gap-1 text-xs">
      <span className={cn(over ? 'font-medium text-amber-700 dark:text-amber-400' : 'text-muted-foreground')}>
        spent {formatMoney(trip.spent)}
        {budget !== null ? ` of ${formatMoney(trip.budget!)}` : ''}
      </span>
      {budget !== null ? (
        <div
          className="h-1.5 w-full overflow-hidden rounded-full bg-muted"
          role="meter"
          aria-label={`${trip.name} spend against budget`}
          aria-valuemin={0}
          aria-valuemax={budget}
          aria-valuenow={spent}
        >
          <div
            className={cn('h-full rounded-full', over ? 'bg-amber-500' : 'bg-foreground/70')}
            style={{ width: `${budget > 0 ? Math.min(100, (spent / budget) * 100) : 100}%` }}
          />
        </div>
      ) : null}
    </div>
  )
}

export function TripExpenses({ tripId }: { tripId: string }) {
  const [rows, setRows] = useState<Expense[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let current = true
    api.listTripExpenses(tripId).then(
      (found) => current && setRows(found),
      (caught: unknown) => current && setError(describeApiError(caught)),
    )
    return () => {
      current = false
    }
  }, [tripId])

  if (error) return <p className="text-xs text-destructive">{error}</p>
  if (rows === null) return <p className="text-xs text-muted-foreground">Loading expenses…</p>
  if (rows.length === 0) return <p className="text-xs text-muted-foreground">No expenses in this trip.</p>
  return (
    <ul className="mt-1 flex flex-col gap-0.5 text-xs">
      {rows.map((row) => (
        <li key={row.id} className="flex justify-between gap-2">
          <span className="truncate">
            {formatIsoDay(row.date)} · {row.counterparty ?? 'Unknown'}
          </span>
          <span className="shrink-0 tabular-nums">{formatMoney(row.amount, row.currency)}</span>
        </li>
      ))}
    </ul>
  )
}
