# 002/05 — Trip budget

## Goal
Each trip can have a budget, and the owner sees what the trip has cost against it.

## Scope
- Optional `budget` on a trip (the column exists from 01), edited in the trips dialog.
- Trip spend = debits linked to the trip, `not_spending` excluded; returned by `GET /finance/trips`.
- Trips dialog shows "spent €840 of €1,200" with a bar; over budget in the warning color. Clicking a trip lists its expenses.

## Acceptance criteria
- Given a trip with linked debits and a budget, when trips are listed, then spend is their sum, excluding `not_spending`. (test)
- Given a trip without a budget, when listed, then spend shows and no bar. (test)
- Given the demo trip with a budget, when the trips dialog opens, then it shows spent of budget; over budget shows in the warning color. (browser)

## Dependencies
002/03.

## Notes
- Implementation plan: [05-trip-budget.plan.md](05-trip-budget.plan.md)

## Verified

2026-12-10. Backend fast suite: 1277 passed; `ruff check`, `tsc`, `lint` clean.

- Spend is the sum of linked debits, `not_spending` excluded: `test_trip_spend_query_excludes_not_spending`, `test_with_spend_adds_totals`. Pass.
- Trip without a budget: `test_trip_without_budget_has_spend_and_no_budget`. In the browser the same trip showed "spent €0.00" with no bar. Pass.
- Trips dialog (browser, demo user, local app on :5175/:8002): the demo data had been reset by another session with main-branch code, so Lisbon had no budget and no linked rows. Editing Lisbon to a €500 budget linked its rows and showed "spent €20.31 of €500.00" with a 4% bar in the normal color. A €10 budget showed "spent €20.31 of €10.00", text and full bar in amber. Clicking the trip name listed its expense (Nov 20, Biomarkt am Ufer, −€20.31). Pass.

The demo reset now gives Lisbon a €500 budget below its spend, so a fresh demo shows the over-budget color. Not re-run here, to leave the shared test data alone while another session uses it; Lisbon is left with a €10 budget until the next reset.

PR: https://github.com/borbalita/folio/pull/140
