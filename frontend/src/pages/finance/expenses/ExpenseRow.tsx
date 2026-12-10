import { Checkbox } from '@/components/ui/checkbox'
import type { CategoryKey, Expense, ExpenseLabel } from '@/lib/api'
import { CATEGORIES, CATEGORY_KEYS, formatMoney } from '@/lib/expenses'
import { formatIsoDay } from '@/lib/format'
import { LabelChips } from './LabelChips'
import { SourceBadge } from './SourceBadge'

interface Props {
  expense: Expense
  allLabels: ExpenseLabel[]
  tripName: string | undefined
  busy: boolean
  selected: boolean
  /** `range` is true for a Shift-click. */
  onSelect: (checked: boolean, range: boolean) => void
  onCategory: (category: CategoryKey) => void
  onAddLabel: (name: string) => Promise<void>
  onRemoveLabel: (label: ExpenseLabel) => void
}

export function ExpenseRow({
  expense,
  allLabels,
  tripName,
  busy,
  selected,
  onSelect,
  onCategory,
  onAddLabel,
  onRemoveLabel,
}: Props) {
  const day = formatIsoDay(expense.date) ?? expense.date
  const rowName = `${expense.counterparty ?? 'Unknown'} on ${day}`
  return (
    <tr
      data-row-id={expense.id}
      className={`border-b align-top last:border-0 ${busy ? 'opacity-60' : ''} ${
        selected ? 'bg-primary/10' : ''
      }`}
    >
      <td className="py-2 pr-3 pl-2">
        <Checkbox
          aria-label={`Select ${rowName}`}
          checked={selected}
          onCheckedChange={(checked, details) =>
            onSelect(checked, details.event instanceof MouseEvent && details.event.shiftKey)
          }
        />
      </td>
      <td className="py-2 pr-3 whitespace-nowrap">{day}</td>
      <td className="py-2 pr-3">
        <div>{expense.counterparty ?? '—'}</div>
        {expense.remittance ? (
          <div className="line-clamp-1 text-xs text-muted-foreground">{expense.remittance}</div>
        ) : null}
      </td>
      <td className="py-2 pr-3 text-right whitespace-nowrap tabular-nums">
        {formatMoney(expense.amount, expense.currency)}
      </td>
      <td className="py-2 pr-3">
        <select
          aria-label={`Category for ${rowName}`}
          value={expense.category ?? ''}
          disabled={busy}
          onChange={(event) => onCategory(event.target.value as CategoryKey)}
          className="h-7 rounded-md border border-input bg-transparent px-1.5 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50 dark:bg-input/30"
        >
          {expense.category === null ? (
            <option value="" disabled>
              Uncategorized
            </option>
          ) : null}
          {CATEGORY_KEYS.map((key) => (
            <option key={key} value={key}>
              {CATEGORIES[key]}
            </option>
          ))}
        </select>
      </td>
      <td className="py-2 pr-3">
        <LabelChips
          rowName={rowName}
          labels={expense.labels}
          allLabels={allLabels}
          disabled={busy}
          onAdd={onAddLabel}
          onRemove={onRemoveLabel}
        />
      </td>
      <td className="py-2">
        <SourceBadge expense={expense} tripName={tripName} />
      </td>
    </tr>
  )
}
