import { Checkbox } from '@/components/ui/checkbox'
import type { CategoryKey, Expense, ExpenseLabel, Trip } from '@/lib/api'
import { ExpenseRow } from './ExpenseRow'
import { useDragSelect } from './useDragSelect'

interface Props {
  rows: Expense[]
  allLabels: ExpenseLabel[]
  trips: Trip[]
  busyIds: Set<string>
  selected: Set<string>
  onSelect: (expense: Expense, checked: boolean, range: boolean) => void
  onSelectAll: (checked: boolean) => void
  onSelection: (next: Set<string>) => void
  onCategory: (expense: Expense, category: CategoryKey) => void
  onAddLabel: (expense: Expense, name: string) => Promise<void>
  onRemoveLabel: (expense: Expense, label: ExpenseLabel) => void
}

export function ExpenseTable({
  rows,
  allLabels,
  trips,
  busyIds,
  selected,
  onSelect,
  onSelectAll,
  onSelection,
  ...actions
}: Props) {
  const { box, handlers } = useDragSelect(selected, onSelection)
  const chosen = rows.filter((expense) => selected.has(expense.id)).length
  const all = chosen > 0 && chosen === rows.length
  return (
    <div {...handlers} className={`relative ${box ? 'select-none' : ''}`}>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-muted-foreground">
            <tr className="border-b">
              <th className="w-8 py-2 pr-3 pl-2">
                <Checkbox
                  aria-label="Select all shown expenses"
                  checked={all}
                  indeterminate={chosen > 0 && !all}
                  onCheckedChange={(checked) => onSelectAll(checked)}
                />
              </th>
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
                selected={selected.has(expense.id)}
                onSelect={(checked, range) => onSelect(expense, checked, range)}
                onCategory={(category) => actions.onCategory(expense, category)}
                onAddLabel={(name) => actions.onAddLabel(expense, name)}
                onRemoveLabel={(label) => actions.onRemoveLabel(expense, label)}
              />
            ))}
          </tbody>
        </table>
      </div>
      {box ? (
        <div
          aria-hidden
          className="pointer-events-none absolute rounded-sm border border-primary bg-primary/15"
          style={box}
        />
      ) : null}
    </div>
  )
}
