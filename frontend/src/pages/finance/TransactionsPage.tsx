import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { Button } from '@/components/ui/button'
import {
  api,
  type Expense,
  type ExpenseCorrection,
  type ExpenseLabel,
  type ExpenseMonth,
  type ExpenseTab,
  type TripWithSpend,
} from '@/lib/api'
import { type BarFilter, CATEGORIES, formatMoney, parseMonth, parseTab } from '@/lib/expenses'
import { describeApiError } from '@/lib/http'
import { useRefresh } from '@/lib/useRefresh'
import { BulkBar } from './expenses/BulkBar'
import { ExpenseTable } from './expenses/ExpenseTable'
import { MonthSwitcher } from './expenses/MonthSwitcher'
import { type Bar, SpendingBars } from './expenses/SpendingBars'
import { TripsDialog } from './expenses/TripsDialog'
import { useRowSelection } from './expenses/useRowSelection'

const TAB_NAMES: Record<ExpenseTab, string> = {
  personal: 'Personal',
  work: 'Work',
  not_counted: 'Not counted',
}

function needsReview(expense: Expense): boolean {
  return expense.needsReview || expense.category === null
}

function matches(expense: Expense, filter: BarFilter): boolean {
  return filter.kind === 'category'
    ? expense.category === filter.category
    : expense.labels.some((label) => label.name === filter.name)
}

function sameFilter(a: BarFilter | null, b: BarFilter): boolean {
  if (a?.kind === 'category' && b.kind === 'category') {
    return a.category === b.category
  }
  return a?.kind === 'label' && b.kind === 'label' && a.name === b.name
}

export function TransactionsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const month = parseMonth(searchParams.get('month'))
  const tab = parseTab(searchParams.get('tab'))

  const [data, setData] = useState<ExpenseMonth | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [labels, setLabels] = useState<ExpenseLabel[]>([])
  const [trips, setTrips] = useState<TripWithSpend[]>([])
  const [barFilter, setBarFilter] = useState<BarFilter | null>(null)
  const [reviewOnly, setReviewOnly] = useState(false)
  const [busyIds, setBusyIds] = useState<Set<string>>(new Set())
  const [tripsOpen, setTripsOpen] = useState(false)
  const [bulkBusy, setBulkBusy] = useState(false)

  // Only the latest request may set the data, so a slow answer for a month left behind is dropped.
  const latestRequest = useRef(0)
  const reload = useCallback(async () => {
    const request = ++latestRequest.current
    try {
      const result = await api.listExpenses(month, tab)
      if (request === latestRequest.current) {
        setData(result)
        setLoadError(null)
      }
    } catch (caught) {
      if (request === latestRequest.current) {
        setLoadError(describeApiError(caught))
      }
    }
  }, [month, tab])

  useEffect(() => {
    const request = ++latestRequest.current
    api.listExpenses(month, tab).then(
      (result) => {
        if (request === latestRequest.current) {
          setData(result)
          setLoadError(null)
        }
      },
      (caught: unknown) => {
        if (request === latestRequest.current) {
          setLoadError(describeApiError(caught))
        }
      },
    )
  }, [month, tab])

  const refresh = useCallback(() => void reload(), [reload])
  useRefresh(refresh)

  useEffect(() => {
    const failed = (caught: unknown) => setActionError(describeApiError(caught))
    api.listLabels().then(setLabels, failed)
    api.listTrips().then(setTrips, failed)
  }, [])

  function clearFilters() {
    setBarFilter(null)
    setReviewOnly(false)
  }

  function show(next: { month?: string; tab?: ExpenseTab }) {
    clearFilters()
    setSearchParams({ month: next.month ?? month, tab: next.tab ?? tab })
  }

  async function correct(expense: Expense, change: Omit<ExpenseCorrection, 'ids'>) {
    setActionError(null)
    setBusyIds((ids) => new Set(ids).add(expense.id))
    try {
      await api.correctExpenses({ ids: [expense.id], ...change })
      await reload()
    } catch (caught) {
      setActionError(describeApiError(caught))
    } finally {
      setBusyIds((ids) => {
        const next = new Set(ids)
        next.delete(expense.id)
        return next
      })
    }
  }

  /** The label with this name, created first when it is new; null when that failed. */
  async function findOrCreateLabel(name: string): Promise<ExpenseLabel | null> {
    const known = labels.find((label) => label.name.toLowerCase() === name.toLowerCase())
    if (known) {
      return known
    }
    try {
      const created = await api.createLabel(name)
      setLabels(await api.listLabels())
      return created
    } catch (caught) {
      setActionError(describeApiError(caught))
      return null
    }
  }

  async function addLabel(expense: Expense, name: string) {
    const label = await findOrCreateLabel(name)
    if (label && !expense.labels.some((own) => own.id === label.id)) {
      await correct(expense, { addLabels: [label.id] })
    }
  }

  /** One PATCH for every selected row, then the month again. */
  async function correctSelected(change: Omit<ExpenseCorrection, 'ids'>) {
    const ids = [...selection.selected]
    setActionError(null)
    setBulkBusy(true)
    try {
      await api.correctExpenses({ ids, ...change })
      await reload()
    } catch (caught) {
      setActionError(describeApiError(caught))
    } finally {
      setBulkBusy(false)
    }
  }

  async function addLabelToSelected(name: string) {
    const label = await findOrCreateLabel(name)
    if (label) {
      await correctSelected({ addLabels: [label.id] })
    }
  }

  async function tripsChanged() {
    setTrips(await api.listTrips())
    await reload()
  }

  function toggleBar(filter: BarFilter) {
    setBarFilter((active) => (sameFilter(active, filter) ? null : filter))
  }

  function bar(key: string, name: string, total: string, filter: BarFilter): Bar {
    return {
      key,
      name,
      total,
      active: sameFilter(barFilter, filter),
      onClick: () => toggleBar(filter),
    }
  }

  const current = data && data.month === month && data.tab === tab ? data : null
  const reviewCount = current ? current.rows.filter(needsReview).length : 0
  const rows = (current?.rows ?? []).filter(
    (expense) =>
      (!reviewOnly || needsReview(expense)) && (barFilter === null || matches(expense, barFilter)),
  )
  // A month, tab or filter change starts a new selection.
  const selection = useRowSelection(
    rows.map((expense) => expense.id),
    JSON.stringify([month, tab, barFilter, reviewOnly]),
  )
  const selectedRows = rows.filter((expense) => selection.selected.has(expense.id))
  const categoryBars = (current?.categories ?? []).map(({ category, total }) =>
    bar(category ?? 'uncategorized', category ? CATEGORIES[category] : 'Uncategorized', total, {
      kind: 'category',
      category,
    }),
  )
  const labelBars = (current?.labels ?? []).map(({ name, total }) =>
    bar(name, name, total, { kind: 'label', name }),
  )

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-lg font-semibold">Expenses</h1>
        <Button variant="outline" size="sm" onClick={() => setTripsOpen(true)}>
          Trips
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <div role="tablist" aria-label="Expense tabs" className="flex rounded-lg bg-muted p-0.5">
          {(['personal', 'work'] as const).map((name) => (
            <button
              key={name}
              type="button"
              role="tab"
              aria-selected={tab === name}
              onClick={() => show({ tab: name })}
              className={`rounded-md px-3 py-1 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring/50 ${
                tab === name ? 'bg-background font-medium shadow-sm' : 'text-muted-foreground'
              }`}
            >
              {TAB_NAMES[name]}
            </button>
          ))}
        </div>
        <MonthSwitcher month={month} onChange={(next) => show({ month: next })} />
        <span className="text-sm">
          Total{' '}
          <span className="font-semibold tabular-nums">
            {current ? formatMoney(current.total) : '…'}
          </span>
        </span>
        <Button
          variant={reviewOnly ? 'secondary' : 'outline'}
          size="sm"
          aria-pressed={reviewOnly}
          onClick={() => setReviewOnly((on) => !on)}
        >
          Needs review ({reviewCount})
        </Button>
        {tab === 'not_counted' ? (
          <span className="text-sm font-medium">{TAB_NAMES.not_counted}</span>
        ) : (
          <Link
            to={`?month=${month}&tab=not_counted`}
            onClick={clearFilters}
            className="text-sm text-muted-foreground underline-offset-4 hover:underline"
          >
            Not counted
          </Link>
        )}
      </div>

      {loadError ? <p className="text-sm text-destructive">{loadError}</p> : null}
      {actionError ? <p className="text-sm text-destructive">{actionError}</p> : null}

      {current === null && !loadError ? (
        <p className="text-sm text-muted-foreground">Loading expenses…</p>
      ) : null}

      {current ? (
        <>
          <div className="flex flex-col gap-3 md:flex-row">
            {tab === 'personal' ? <SpendingBars title="By category" bars={categoryBars} /> : null}
            <SpendingBars title="By label" bars={labelBars} />
          </div>

          {barFilter || reviewOnly ? (
            <p className="text-xs text-muted-foreground">
              Showing {rows.length} of {current.rows.length}.{' '}
              <button type="button" className="underline underline-offset-4" onClick={clearFilters}>
                Clear filters
              </button>
            </p>
          ) : null}

          {selectedRows.length > 0 ? (
            <BulkBar
              rows={selectedRows}
              allLabels={labels}
              busy={bulkBusy}
              onCategory={(category) => void correctSelected({ category })}
              onAddLabel={addLabelToSelected}
              onRemoveLabel={(labelId) => void correctSelected({ removeLabels: [labelId] })}
              onClear={selection.clear}
            />
          ) : null}

          {rows.length === 0 ? (
            <p className="text-sm text-muted-foreground">No expenses to show.</p>
          ) : (
            <ExpenseTable
              rows={rows}
              allLabels={labels}
              trips={trips}
              busyIds={bulkBusy ? new Set(selection.selected) : busyIds}
              selected={selection.selected}
              onSelect={(expense, checked, range) => selection.toggle(expense.id, checked, range)}
              onSelectAll={selection.toggleAll}
              onSelection={selection.setSelected}
              onCategory={(expense, category) => void correct(expense, { category })}
              onAddLabel={addLabel}
              onRemoveLabel={(expense, label) => void correct(expense, { removeLabels: [label.id] })}
            />
          )}
          {/* Room below the list so the fixed bulk bar never covers the last row. */}
          {selectedRows.length > 0 ? <div className="h-20" aria-hidden /> : null}
        </>
      ) : null}

      <TripsDialog
        open={tripsOpen}
        onOpenChange={setTripsOpen}
        trips={trips}
        onChanged={tripsChanged}
      />
    </div>
  )
}
