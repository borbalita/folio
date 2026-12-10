# 002/03 — Expenses page: tabs, month, charts

## Goal
The Transactions page shows one month of expenses at a time, split into Personal and Work, with charts and inline editing.

## Scope
- Tabs Personal / Work; a "Not counted" link for `not_spending`.
- Month switcher (‹ ›), current month by default, kept in the URL (`?month=2026-12&tab=work`).
- Month total; bars per category (Personal) and per label (both tabs), plain SVG/CSS. Clicking a bar filters the list.
- Rows: date, counterparty, amount, category select, label chips (add from list or type a new one), source badge (Rule, Trip: name, You, Merchant, AI).
- "Needs review" filter with count.
- Trips dialog: list, add, edit, delete.

## Acceptance criteria
- Given the demo user on Transactions, when it opens, then it shows the current month on the Personal tab with a total and both charts. (browser)
- Given ‹, when clicked, then the previous month loads and the URL changes. (browser)
- Given the Work tab, when opened, then only work expenses and a per-label chart show. (browser)
- Given a row's category changed to Work, when saved, then it leaves Personal, appears under Work, and its badge reads You. (browser)
- Given a new label typed on a row, when saved, then it is added to the list and shows on the row. (browser)
- Given the Mary payment needing review, when the filter is on, then it is listed; after setting a category it disappears from the filter. (browser)
- Given a trip added over a demo date range, when saved, then those rows show Vacation with the trip badge. (browser)
- `pnpm exec tsc -b --noEmit` and `pnpm lint` pass. (test)

## Dependencies
002/01. Works without 02 (demo data is pre-classified).

## Notes
- Implementation plan: [03-expenses-page.plan.md](03-expenses-page.plan.md)

## Verified

2026-12-10, as the demo user on the local app (worktree backend :8000, frontend :5173, test project).

- Opens on the current month (December 2026), Personal tab, total €1,476.53, "By category" and "By label" charts. Pass.
- ‹ loads November 2026 and the URL becomes `?month=2026-11&tab=personal`. Pass.
- Work tab (November): only Nordhafen Hosting (Work, label software, badge You) and the per-label chart; no category chart. Pass.
- Buchhandlung Seitenwind set from Shopping to Work: gone from Personal (total €1,392.71), listed under Work with badge You. Pass.
- Typed new label "books" on that row: created, shown as a chip and in the "By label" chart. Pass.
- Needs review (1) in November lists only the €37.50 Mary payment; after setting its category the filter shows 0 rows and the count is 0. Pass.
- Trip "Hamburg" added for 5–7 December: Hausverwaltung Kranich and Kaya Brandt now read Vacation with "Trip: Hamburg"; the Mary payment on 5 December stays Rule (rules win over trips). Pass.
- `pnpm exec tsc -b --noEmit` and `pnpm lint`: pass.

Demo data reset afterwards with `uv run python -m app.demo.reset`. The sidebar entry and route still say Transactions; the page heading reads Expenses.

PR: https://github.com/borbalita/folio/pull/140
