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
- Implementation plan: not written yet.
