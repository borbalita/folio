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
- Implementation plan: not written yet.
