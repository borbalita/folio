# 002/01 — Categories, rules and corrections

## Goal
Debits carry a category and labels set by code rules, trips and merchant memory, and the owner can correct them through the API.

## Scope
- Migration: category columns on `transactions`; `labels` (seeded), `transaction_labels`, `trips`.
- `app/finance/categories.py`: category list, rules (PayPal funding and own-account transfers → `not_spending`; Mary ÷ 5 → `sports`, otherwise `sports` + `needs_review`), counterparty normalization.
- Classifier layers 1–3 (rules, trip, merchant memory), run at the end of sync for new debits; LLM layer comes in 02.
- API: `GET /finance/expenses`, `PATCH /finance/expenses`, `GET/POST /finance/labels`, trips CRUD; trip changes reclassify non-owner debits in range.
- Demo base state: a trip, a Mary payment, a PayPal funding debit, a few owner corrections.

## Acceptance criteria
- Given a bank debit to PayPal Europe, when classified, then it is `not_spending` from `rule`. (test)
- Given a transfer to the IBAN of one of the owner's accounts, when classified, then it is `not_spending`. (test)
- Given a PayPal payment to Mary of €40, when classified, then it is `sports` without review; given €37.50, then `sports` with `needs_review`. (test)
- Given a trip 3–10 Aug, when a debit on 5 Aug is classified, then it is `vacation` from `trip` with that `trip_id`. (test)
- Given the owner corrected "REWE Markt 123" to regular + grocery store, when "REWE Markt 456" arrives, then it gets the same from `merchant`. (test)
- Given an owner-corrected row, when sync, backfill or a new trip runs, then its category and labels are unchanged. (test)
- Given `PATCH /finance/expenses` with three ids, when called, then all three take the category, source `owner`, `needs_review` false. (test)
- Given a month and tab, when `GET /finance/expenses` is called, then it returns only that month's debits for that tab, with totals per category and label that match the rows. (test)
- Given a user other than the owner, when any new route is called, then 403. (test)
- Given credits, when the month is listed, then they are absent. (test)

## Dependencies
None.

## Notes
- Implementation plan: [01-categories-and-corrections.plan.md](01-categories-and-corrections.plan.md)

## Verified

2026-12-10, on branch `feat/finance-expense-categories`; fast suite `uv run pytest -m "not integration"`: 1261 passed, 1 failed (`tests/evals/test_scenario.py::test_real_or_ai_newsletter_domains_are_reported`, which already failed before this task).

- PayPal Europe debit → `not_spending` from `rule`: `tests/finance/test_classifier.py::test_paypal_funding_is_not_spending`. Pass.
- Transfer to an own IBAN → `not_spending`: `test_transfer_to_own_account_is_not_spending`. Pass.
- Mary €40 / €37.50: `test_mary_round_amount_is_sports`, `test_mary_odd_amount_needs_review`. Pass.
- Trip 3–10 Aug, debit 5 Aug → `vacation` from `trip` with its id: `test_debit_in_trip_is_vacation`. Pass.
- REWE Markt 123 corrected → REWE Markt 456 gets it from `merchant`: `test_merchant_memory_copies_category_and_labels`, `test_memory_takes_latest_owner_row`. Pass.
- Owner rows unchanged by sync, backfill and trips: `test_owner_rows_are_never_proposed`, `tests/database/test_expenses.py::test_classify_query_skips_owner_rows_and_credits` (all three scopes). Pass.
- `PATCH /finance/expenses` with three ids: `tests/api/test_finance_expenses.py::test_patch_sets_owner_category`, `tests/database/test_expenses.py::test_correct_sets_owner_and_clears_review`. Pass.
- `GET /finance/expenses` month and tab, totals match rows: `test_get_expenses_passes_month_and_tab`, `test_month_query_filters_month_tab_and_debits`, `test_month_totals_match_rows`. Pass.
- Other user → 403 on every new route: `test_expense_routes_are_owner_only`. Pass.
- Credits absent: `test_month_query_filters_month_tab_and_debits` (`amount < 0`), `test_credits_are_never_classified`. Pass.

Migration: `alembic upgrade head` (1b1a67f3980a → 5f3c1e2a9d47) ran on the test project; `alembic check` found no drift. `app.demo.reset` reseeded 46 transactions: the Lisbon trip tags 8 debits vacation, merchant memory copies the owner's corrections to 9, the rules give 2 not-spending and 2 sports (the €37.50 one flagged for review), 10 default labels, 17 transaction labels.

PR: https://github.com/borbalita/folio/pull/140
