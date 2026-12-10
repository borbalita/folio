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
- Implementation plan: not written yet.
