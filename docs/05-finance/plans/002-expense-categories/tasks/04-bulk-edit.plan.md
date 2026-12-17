# 002/04 — implementation plan

Frontend only. `PATCH /finance/expenses` already takes many `ids`, and adding a label a row already has does nothing (`on_conflict_do_nothing`). So one request per bulk action is enough, and "each row gains the label once" holds on the server.

## Files

- `pages/finance/expenses/useRowSelection.ts`: the selected ids and the anchor id for Shift-click ranges. Changing month, tab or filter clears the selection.
- `pages/finance/expenses/useDragSelect.ts`: pointer events on the table body. A drag starts only on empty row space, never on an `input`, `select`, `button`, `a` or label chip. It draws a box and selects the rows it touches. Ctrl or Cmd adds to the current selection.
- `pages/finance/expenses/BulkBar.tsx`: "N selected → set category · add label · remove label · clear". Each action sends one PATCH and then refetches the month.
- `ExpenseTable.tsx` and `ExpenseRow.tsx`: a checkbox per row, and a highlight on selected rows.

## Criteria → checks

All criteria are `(browser)` as the demo user, except `tsc` and `lint` (test).
