# 002/03 — implementation plan

## Files

- The Transactions page becomes the expenses page. It is split into small components in the page's folder: tabs and month switcher, charts, rows, label picker and trips dialog.
- A category list in the frontend mirrors `CATEGORIES` in `app/finance/categories.py`.
- The page uses the API from 002/01: `GET/PATCH /finance/expenses`, `GET/POST /finance/labels`, and `GET/POST/PATCH/DELETE /finance/trips`.

## Design

- Month and tab live in the URL search params. The page defaults to the current month and the Personal tab.
- The bars are plain CSS, with no chart library. Clicking a bar filters the loaded rows on the client.
- Any change refetches the month: a category change, a label change, or a trip change. The server decides the tab and reclassifies the trip range, so the page doesn't duplicate that logic.

## Criteria → checks

All criteria are `(browser)` as the demo user on the local app. The exception is `tsc` and `lint` (test).
