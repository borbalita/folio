# 002/05 — implementation plan

## Backend (`app/database/expenses.py`, `app/api/finance.py`)

- `trip_spend_query(user_id)` sums the user's debits per `trip_id`. It leaves out `not_spending` and returns positive totals.
- `with_spend(trips, spend)` is pure. Each trip gets `spent`, which is `"0.00"` when nothing is linked. `budget` stays `None` when the trip has none, and then the UI draws no bar.
- `list_trips` returns trips with `spent`.
- `trip_expenses(user_id, trip_id)` lists the trip's debits, newest first. It returns 404 when the trip is not the user's. The route is `GET /finance/trips/{id}/expenses`, which the dialog calls when a trip is clicked.
- Demo: the Lisbon trip gets a €500 budget. Its spend is above that, so the dialog shows the over-budget color.

## Frontend

- In the trips dialog, each trip shows "spent €X of €Y" with a bar when it has a budget. The bar and amount use the warning color when spend is over budget. A trip without a budget shows only "spent €X".
- Clicking a trip expands its expense list: date, counterparty, amount.

## Criteria → checks

| Criterion | Check |
|---|---|
| spend = sum, excluding `not_spending` | `test_trip_spend_query_excludes_not_spending`, `test_with_spend_adds_totals` |
| no budget → spend, no bar | `test_trip_without_budget_has_spend_and_no_budget` |
| demo dialog: spent of budget, warning when over | browser |
