# 002 — Expense categories, labels and a monthly overview

- Created: 2026-12-09
- Status: In progress
- Current stage: tasks 01, 03, 04 and 05 done; 02 built, two manual checks open (owner skim after backfill on prod, Enable Banking terms)

## Approval state

- 2026-12-09: in chat, the owner asked for a tool to organize bank and PayPal expenses: one category per expense, labels on top, proposals they can correct, corrections used for later proposals, and a monthly view with charts. Settled one question at a time:
  - Abroad = **trips the owner enters** (name, start, end), stored as their own record; expenses in a trip are vacation and linked to the trip. A per-trip budget is a later task in this plan (05).
  - PayPal double counting: **approach A**. Bank debits that fund PayPal, and moves between own accounts, get the category **Not spending** and stay out of the charts. Linking each PayPal payment to its bank debit (plan 001 deferred it here) is moved to a later plan.
  - Categorizing happens **on the Transactions page**, which opens on the current month, with charts above the list. Two tabs: **Personal** and **Work**, each with a monthly overview.
  - Multi-select by **drag box**, plus Shift-click and checkboxes, with a bulk bar.
  - Classifier **approach A**: code rules → trips → merchant memory → LLM, first match wins; the owner's corrections are never overwritten.
  - Labels: **a seeded list that grows**; the LLM picks only from it. Categories fixed in code as named.
  - Data: category columns **on `transactions`** (owner's suggestion) rather than a separate table.
  - The owner asked whether sending their own data to OpenAI is allowed; answered (household exemption, no IBANs sent) with a `(manual)` check of Enable Banking's terms in 02.
  - Design approved.
- 2026-12-09: the owner approved the written spec. Mary payments not divisible by 5 are proposed as sports with `needs_review`.

## Problem

Folio stores the owner's N26, ING and PayPal transactions but says nothing about where the money goes. The owner wants every expense sorted into one category, tagged with labels, and a monthly picture of personal and work spending, with as little manual sorting as possible.

## Current system

- **Transactions:** `transactions` ([transaction.py](../../../../backend/app/database/models/finance/transaction.py)): account, booking date, signed amount (negative = debit), currency, counterparty name and IBAN, remittance, raw. Sync ([transaction_sync.py](../../../../backend/app/finance/transaction_sync.py)) only inserts new rows (dedup key), then runs invoice matching.
- **Page:** [TransactionsPage.tsx](../../../../frontend/src/pages/finance/TransactionsPage.tsx) lists up to 1000 rows from `GET /finance/transactions`, no filters.
- **Access:** Finance routes are owner-only; the demo user has invented transactions ([base_state.py](../../../../backend/app/demo/base_state.py)).
- **Not built:** PayPal ↔ bank linking, transfers, categories (plan 001 non-goals).

## Goals and non-goals

Goals:

- Each debit has exactly one category and zero or more labels, proposed automatically and editable.
- Corrections are kept and steer later proposals.
- Transactions page: Personal and Work tabs, one month at a time (current month by default), monthly total and charts.
- Trips (name, dates) mark vacation expenses; later, a budget per trip.

Non-goals: linking PayPal payments to bank debits; budgets per category; incoming money in charts; a year view or CSV export; editing categories in the UI; Amazon order integration; categories in Finance chat.

## Decisions

- **Categories** (fixed in code): `vacation`, `work`, `sports`, `concerts`, `presents`, `shopping`, `regular`, `not_spending`. Display names: Vacation, Work, Sports, Concerts, Presents, Shopping, Regular expenses, Not spending.
- **Only debits are categorized.** Credits (salary, refunds) are hidden from the expense list and charts.
- **Not spending** covers bank debits that fund PayPal, transfers between the owner's own accounts, and anything the owner excludes by hand. Rejected: matching PayPal payments to bank debits (a matching feature of its own; later plan).
- **Columns on `transactions`**, not a side table: one classification per transaction, and sync never updates old rows. Labels in a `labels` table with a `transaction_labels` join, so renames and per-label charts stay simple.
- **Layered classifier, first match wins:**
  1. *Rules* (code): counterparty is PayPal funding or an own account's IBAN → `not_spending`; PayPal payment to a counterparty named like Mary with an amount divisible by 5 → `sports`, other amounts → `sports` with `needs_review`.
  2. *Trip*: booking date inside a trip → `vacation`, `trip_id` set.
  3. *Merchant memory*: the owner's latest correction for the same normalized counterparty → its category and labels.
  4. *LLM* (`expense_classifier_model`, default `gpt-6-luna`): structured output picking one category and labels from the current list, with the owner's soft rules in the prompt (accommodation platforms and festival tickets → vacation; ING is mostly work; Amazon and large purchases → shopping; shop purchases → regular, labelled by shop type) and up to 5 of the owner's corrections for similar counterparties as examples. Low confidence → `needs_review`.
  Rejected: rules only (new shops arrive unsorted); LLM only (can contradict corrections, the Mary rule becomes a guess).
- **Owner corrections win:** `category_source = 'owner'` rows are never reclassified, by sync, backfill or a new trip.
- **What goes to OpenAI:** counterparty name, remittance text, amount, currency, date, account name. Never IBANs or raw bank JSON.
- **Labels:** seeded list (grocery store, drugstore, restaurant, café, transport, pharmacy, clothes, software, travel, hardware); the owner adds new ones inline; the LLM may not invent labels.
- **Selection:** checkbox per row, Shift-click range, and a drag box (pointer events, no library).

## Design

```text
bank sync ─► store new rows ─► matching ─► classify(new debits)
                                               │ rules → trip → merchant memory → LLM
                                               ▼
                         transactions.category / category_source / needs_review / trip_id
                         transaction_labels ─► labels

Transactions page
  [Personal | Work]  ‹ December 2026 ›     total €…     [Needs review (3)]  [Not counted]
  ┌ bars per category (Personal) ┐ ┌ bars per label ┐      [+ Trip]
  rows: ☐ date · counterparty · amount · [category ▾] · label chips · source badge
  bulk bar when selected: "12 selected → set category · add label"
```

- **Schema (Alembic):** `transactions` gains `category text null`, `category_source text null` (`rule`, `trip`, `merchant`, `ai`, `owner`), `needs_review bool default false`, `trip_id uuid null → trips`. New `labels (id, user_id, name unique per user)`, `transaction_labels (transaction_id, label_id)`, `trips (id, user_id, name, start_date, end_date, budget numeric null)`. RLS on with no policies, like the other finance tables.
- **Backend** `app/finance/categories.py` (category list, rules, merchant key normalization), `app/finance/classifier.py` (layers, LLM call), `app/database/expenses.py` (month queries, totals, corrections, trips, labels). Classification runs at the end of `sync_user` for new debits, and from `python -m app.finance.classify_backfill` once over history.
- **API** (owner-only, under `/finance`):
  - `GET /expenses?month=YYYY-MM&tab=personal|work|not_counted&needs_review=` → rows plus totals per category and per label for that month and tab.
  - `PATCH /expenses` `{ids, category?, add_labels?, remove_labels?}` → sets `category_source='owner'`, clears `needs_review`.
  - `GET/POST /labels`, `GET/POST/PATCH/DELETE /trips`. Creating or changing a trip reclassifies non-owner debits in its range.
- **Tabs:** Personal = every category except `work` and `not_spending`; Work = `work`; Not counted = `not_spending`. Uncategorized debits (LLM failed) show in Personal with `needs_review`.
- **Frontend:** `TransactionsPage` becomes the expenses page: tabs, month switcher, charts (plain SVG/CSS bars; no chart library), rows with a category select and label chips, source badge, filters for needs review, selection plus bulk bar, a trips dialog.
- **Failure modes:** LLM error or timeout → row left uncategorized with `needs_review`, retried by the next sync; never blocks the sync.
- **Demo:** the demo base state gets a trip, a Mary-style PayPal payment, a PayPal funding debit and a few owner corrections, all categorized so the page is full without an LLM call.
- **Privacy:** the privacy page says transaction counterparty, text, amount and date go to OpenAI to propose a category; trips and labels are stored.

## Success criteria

1. Every debit in a month shows one category, its labels and where the proposal came from.
2. Corrections stick, and the next expense from that counterparty gets the corrected category and labels.
3. Personal and Work tabs show the selected month's total and per-category / per-label charts; Not spending is excluded from both.
4. Adding a trip turns its date range's non-corrected expenses into vacation.
5. Many rows can be selected by dragging and recategorized at once.

## Tasks

- [x] [01 — Categories, rules and corrections](tasks/01-categories-and-corrections.md)
- [ ] [02 — LLM classifier and backfill](tasks/02-llm-classifier.md)
- [x] [03 — Expenses page: tabs, month, charts](tasks/03-expenses-page.md)
- [x] [04 — Drag-select and bulk edit](tasks/04-bulk-edit.md)
- [x] [05 — Trip budget](tasks/05-trip-budget.md)
