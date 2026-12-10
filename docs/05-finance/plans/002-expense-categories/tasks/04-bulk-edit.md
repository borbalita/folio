# 002/04 — Drag-select and bulk edit

## Goal
The owner selects many rows at once and recategorizes or labels them in one step.

## Scope
- Checkbox per row; Shift-click selects a range.
- Drag box: press on empty space in the list and drag; every row the box touches is selected (pointer events, no library). Ctrl/Cmd-drag adds to the selection.
- Bulk bar: "N selected → set category · add label · remove label · clear".
- One `PATCH /finance/expenses` per action.

## Acceptance criteria
- Given the demo list, when a box is dragged over five rows, then exactly those five are selected. (browser)
- Given one row checked, when another is Shift-clicked, then all rows between are selected. (browser)
- Given five selected rows, when "set category: Shopping" is chosen, then all five show Shopping with the You badge after reload. (browser)
- Given selected rows, when "add label: travel" is chosen, then each gains the label once, keeping its others. (browser)
- Given a drag that starts on a select or label chip, when moved, then that control works normally and no box appears. (browser)
- `pnpm exec tsc -b --noEmit` and `pnpm lint` pass. (test)

## Dependencies
002/03.

## Notes
- Implementation plan: [04-bulk-edit.plan.md](04-bulk-edit.plan.md)

## Verified

2026-12-10, as the demo user on the local app (worktree backend :8002, frontend :5175, test project). Another session had reset the demo data with main-branch code, so November's rows started uncategorized; the checks don't depend on that.

- Box dragged over the first five November rows: exactly those five checked, "5 selected". The first try selected four, because the bulk bar appeared above the list and shifted the rows mid-drag; the bar is now fixed to the bottom of the screen. Pass after the fix.
- First row checked, third Shift-clicked: rows 1–3 checked, "3 selected". Pass.
- Five selected, "Set category: Shopping": after a reload all five read Shopping with badge You. Pass.
- "Add label: travel" on five rows, then again on three rows where the first also had drugstore: each row shows travel once; the first keeps drugstore. Pass.
- A drag starting on a category select, and one starting on a label chip: no box, nothing selected; the select still opens. Pass.
- `pnpm exec tsc -b --noEmit` and `pnpm lint`: pass.

PR: https://github.com/borbalita/folio/pull/140
