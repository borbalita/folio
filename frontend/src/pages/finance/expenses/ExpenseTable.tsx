import type { CategoryKey, Expense, ExpenseLabel, Trip } from '@/lib/api'
import { ExpenseRow } from './ExpenseRow'

interface Props {
  rows: Expense[]
  allLabels: ExpenseLabel[]
  trips: Trip[]
  busyIds: Set<string>
  onCategory: (expense: Expense, category: CategoryKey) => void
  onAddLabel: (expense: Expense, name: string) => Promise<void>
  onRemoveLabel: (expense: Expense, label: ExpenseLabel) => void
}

export function ExpenseTable({ rows, allLabels, trips, busyIds, ...actions }: Props) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="text-left text-muted-foreground">
          <tr className="border-b">
            <th className="py-2 pr-3 font-medium">Date</th>
            <th className="py-2 pr-3 font-medium">Counterparty</th>
            <th className="py-2 pr-3 text-right font-medium">Amount</th>
            <th className="py-2 pr-3 font-medium">Category</th>
            <th className="py-2 pr-3 font-medium">Labels</th>
            <th className="py-2 font-medium">Source</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((expense) => (
            <ExpenseRow
              key={expense.id}
              expense={expense}
              allLabels={allLabels}
              tripName={trips.find((trip) => trip.id === expense.tripId)?.name}
              busy={busyIds.has(expense.id)}
              onCategory={(category) => actions.onCategory(expense, category)}
              onAddLabel={(name) => actions.onAddLabel(expense, name)}
              onRemoveLabel={(label) => actions.onRemoveLabel(expense, label)}
            />
          ))}
        </tbody>
      </table>
    </div>
  )
}
