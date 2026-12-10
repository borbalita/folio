import type { CategoryKey, CategorySource, ExpenseTab } from '@/lib/api'

/** Mirrors `CATEGORIES` in backend/app/finance/categories.py. */
export const CATEGORIES: Record<CategoryKey, string> = {
  vacation: 'Vacation',
  work: 'Work',
  sports: 'Sports',
  concerts: 'Concerts',
  presents: 'Presents',
  shopping: 'Shopping',
  regular: 'Regular expenses',
  not_spending: 'Not spending',
}

export const CATEGORY_KEYS = Object.keys(CATEGORIES) as CategoryKey[]

export const SOURCE_LABELS: Record<CategorySource, string> = {
  rule: 'Rule',
  trip: 'Trip',
  merchant: 'Merchant',
  ai: 'AI',
  owner: 'You',
}

const TABS: ExpenseTab[] = ['personal', 'work', 'not_counted']

export function parseTab(value: string | null): ExpenseTab {
  return TABS.find((tab) => tab === value) ?? 'personal'
}

/** `YYYY-MM` for the given local date. */
export function monthOf(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`
}

export function parseMonth(value: string | null): string {
  return value && /^\d{4}-(0[1-9]|1[0-2])$/.test(value) ? value : monthOf(new Date())
}

export function shiftMonth(month: string, delta: number): string {
  const [year, monthNumber] = month.split('-').map(Number)
  return monthOf(new Date(year, monthNumber - 1 + delta, 1))
}

export function formatMonth(month: string): string {
  const [year, monthNumber] = month.split('-').map(Number)
  return new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' }).format(
    new Date(year, monthNumber - 1, 1),
  )
}

export function formatMoney(amount: string | number, currency = 'EUR'): string {
  try {
    return new Intl.NumberFormat(undefined, { style: 'currency', currency }).format(Number(amount))
  } catch {
    // Unknown currency codes throw; show the raw value rather than nothing.
    return `${amount} ${currency}`
  }
}

/** A clicked chart bar; narrows the list to one category or one label. */
export type BarFilter = { kind: 'category'; category: CategoryKey | null } | { kind: 'label'; name: string }
