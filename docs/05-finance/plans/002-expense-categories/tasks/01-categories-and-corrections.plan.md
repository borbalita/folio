# 002/01 — Implementation plan

Task: [01-categories-and-corrections.md](01-categories-and-corrections.md). Spec: [../README.md](../README.md).

## Shape

Classification is a pure function over plain facts, like `app/finance/matching.py`; the database module loads the facts, applies the proposals and never touches owner rows. Tests follow the repo's style: pure functions directly, routes with the database module monkeypatched, SQL checked by compiling it.

## Files

- `app/database/models/finance/transaction.py`: `category`, `category_source`, `needs_review` (server default false), `trip_id` (FK `trips.id`, `ON DELETE SET NULL`).
- `app/database/models/finance/label.py`: `Label (id, user_id → users, name, created_at)`, unique `(user_id, name)`; `TransactionLabel (transaction_id → transactions CASCADE, label_id → labels CASCADE)`, composite primary key.
- `app/database/models/finance/trip.py`: `Trip (id, user_id → users, name, start_date, end_date, budget numeric(14,2) null, created_at)`.
- `alembic/versions/<rev>_add_expense_categories.py`: the columns and three tables, `RLS_TABLES = ("labels", "transaction_labels", "trips")`. Written in autogenerate's form because this worktree has no database URL; checked with `alembic upgrade head` / `alembic check` against the test project before the PR.
- `app/finance/categories.py`: `CATEGORIES` (key → display name), `DEFAULT_LABELS`, `merchant_key(name)` (lowercase, digits and punctuation dropped, whitespace collapsed: "REWE Markt 123" and "REWE Markt 456" → `rewe markt`), `WALLET_BANKS = ("PayPal", "TalerPay")` (TalerPay is the demo PayPal).
- `app/finance/classifier.py`:
  - `Debit` (id, booking_date, amount, counterparty_name, counterparty_iban, bank, source), `TripRange`, `Context` (own IBANs, trips, merchant memory `key → (category, labels)`), `Proposal` (category, source, needs_review, trip_id, labels).
  - `classify(debit, ctx) -> Proposal | None`: rules → trip → merchant memory; `None` when nothing matches (02 adds the LLM there).
    - PayPal funding: a debit on a non-wallet account whose counterparty name contains a wallet bank's name.
    - Own transfer: `counterparty_iban` (spaces dropped, upper-cased) in the user's account IBANs.
    - Mary: a debit on a wallet account whose counterparty has the word "mary"; amount ÷ 5 → `sports`, else `sports` + `needs_review`.
  - `propose_all(debits, ctx) -> dict[id, Proposal]`: skips `source == "owner"`; an unmatched debit becomes "uncategorized, needs review" (category, source, trip and labels cleared).
- `app/database/expenses.py`:
  - `classify(user_id, *, only_new: bool, within: tuple[date, date] | None = None, trip_id=None)`: loads the user's debits (`amount < 0`, `category_source IS DISTINCT FROM 'owner'`, plus `category_source IS NULL` when `only_new`, or the date range / trip), builds the context (account IBANs, trips, latest owner row per merchant key by booking date, with its labels), writes proposals and replaces their labels.
  - `list_month(user_id, month, tab, needs_review)`: debits of that month and tab with labels, account name and bank; totals per category and per label as positive amounts (a row counts under each of its labels), and the month total.
  - `correct(user_id, ids, category, add_labels, remove_labels)`: only the user's debits; sets source `owner`, clears `needs_review`; 404 on an unknown id or label.
  - `list_labels(user_id)` (seeds `DEFAULT_LABELS` the first time), `create_label(user_id, name)` (existing name → that label).
  - `list_trips`, `create_trip`, `update_trip`, `delete_trip`: each then reclassifies non-owner debits in the old and new range (delete: the trip's former rows).
- `app/finance/transaction_sync.py`: `sync_all` calls `expenses.classify(user_id, only_new=True)` after matching.
- `app/api/finance.py`: `GET/PATCH /finance/expenses`, `GET/POST /finance/labels`, `GET/POST /finance/trips`, `PATCH/DELETE /finance/trips/{id}`; behind the router's Finance check. `month` is `YYYY-MM`; `tab` is `personal|work|not_counted`; `end_date >= start_date` is validated.
- Demo (`app/demo/base_state.py`, `reset.py`): a trip about two weeks long ending 10 days ago, a TalerPay payment to "Mary Lehmann" (€40) and one of €37.50, a Girokonto debit to "TalerPay Europe" funding it, a transfer to the Alltagskonto IBAN, owner corrections on the first row of a few shops (category + labels), the seeded labels. The build then runs the same `propose_all` over the ledger; rows still unmatched get a fixed `ai` proposal from a demo table, so no row is uncategorized and no model is called. Reset deletes the demo user's trips and labels.
- `frontend/src/pages/legal/PrivacyPage.tsx`: trips and labels are stored with the transactions; "Last updated" today. The OpenAI sentence comes with 02.

## Tests first (one per criterion)

| Criterion | Test |
|---|---|
| PayPal Europe debit → `not_spending` from `rule` | `tests/finance/test_classifier.py::test_paypal_funding_is_not_spending` |
| Transfer to own IBAN → `not_spending` | `test_transfer_to_own_account_is_not_spending` |
| Mary €40 / €37.50 | `test_mary_round_amount_is_sports`, `test_mary_odd_amount_needs_review` |
| Trip 3–10 Aug, debit 5 Aug | `test_debit_in_trip_is_vacation` |
| REWE 123 corrected → REWE 456 | `test_merchant_memory_copies_category_and_labels`; `tests/database/test_expenses.py::test_memory_takes_latest_owner_row` |
| Owner rows untouched | `test_owner_rows_are_never_proposed` (pure); `test_classify_query_skips_owner_rows` (compiled SQL, for sync, backfill and trip paths) |
| PATCH three ids | `tests/api/test_finance_expenses.py::test_patch_sets_owner_category` (route) and `tests/database/test_expenses.py::test_correct_sets_owner_and_clears_review` |
| GET month and tab, totals match rows | `test_month_totals_match_rows` (pure `summarize`), `test_month_query_filters_month_tab_and_debits` (compiled SQL) |
| Other user → 403 | `test_expense_routes_are_owner_only` (every new route) |
| Credits absent | `test_month_query_filters_month_tab_and_debits` (`amount < 0`) and `test_credits_are_never_classified` |

Plus: `test_every_model_table_gets_rls` covers the new tables; `test_demo_base_state` gains "every demo debit has a category; the Mary, funding, trip and owner rows are as described".

## Order

1. Models, migration, RLS test green.
2. `categories.py` + `classifier.py` with their failing tests, then code.
3. `expenses.py` with its tests.
4. Routes, sync hook, tests.
5. Demo base state and reset, tests.
6. Privacy page; `ruff`, fast suite; migration against the test project; `tsc`, `lint`.
