import { formatMoney } from '@/lib/expenses'

export interface Bar {
  key: string
  name: string
  total: string
  active: boolean
  onClick: () => void
}

interface Props {
  title: string
  bars: Bar[]
}

/** Horizontal bars scaled to the largest total; each bar toggles a list filter. */
export function SpendingBars({ title, bars }: Props) {
  const largest = Math.max(...bars.map((bar) => Number(bar.total)), 0)
  return (
    <section className="flex min-w-0 flex-1 flex-col gap-2 rounded-lg border p-3">
      <h2 className="text-sm font-medium">{title}</h2>
      {bars.length === 0 ? (
        <p className="text-xs text-muted-foreground">Nothing this month.</p>
      ) : (
        <ul className="flex flex-col gap-1">
          {bars.map((bar) => (
            <li key={bar.key}>
              <button
                type="button"
                aria-pressed={bar.active}
                aria-label={`${title}: ${bar.name}, ${formatMoney(bar.total)}`}
                onClick={bar.onClick}
                className={`grid w-full grid-cols-[7rem_1fr_auto] items-center gap-2 rounded px-1 py-0.5 text-left text-xs outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring/50 ${
                  bar.active ? 'bg-muted font-medium' : ''
                }`}
              >
                <span className="truncate">{bar.name}</span>
                <span className="h-2.5 rounded-sm bg-muted">
                  <span
                    className={`block h-full rounded-sm ${bar.active ? 'bg-primary' : 'bg-primary/60'}`}
                    style={{ width: largest > 0 ? `${(Number(bar.total) / largest) * 100}%` : 0 }}
                  />
                </span>
                <span className="tabular-nums">{formatMoney(bar.total)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
