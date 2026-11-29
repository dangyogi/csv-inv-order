# CLAUDE.md

`csv_inv_order` is the breakfast inventory/ordering app (`inv-order`, `inv-order-rows`, `inv-order-tables`).
It uses the sibling libraries `csv-app` (CSV database) and `tui-app` (curses UI); see `../CLAUDE.md` for the
workspace layout, venv and tests.

## Action-menu step numbering

The action menu is defined in `csv_inv_order/actions.py`: step id = task × 100 + n, number =
`<task>.<letter>`.  The database (`csv_inv_order/inv-order.csv`) has a `Steps` table with one row per action,
keyed by id, holding its number, name, state and last_run -- the menu reads names/numbers from there (a missing
id is a `KeyError`).

Renumbered 2026-11-29:

| Task | Name | Steps (id: name) |
|---|---|---|
| 1 | Create Month | (a single step, id 1) |
| 2 | Do Inventory | 201 Set Fudge Factors & table_size, 202 Create Inv_checklist, 203 Print Inv_checklist, 204 Do Inventory & Update Inv_checklist, 205 Import Inv_checklist |
| 3 | Create P.O.s | 301 Create Orders, 302 Adjust Orders, 303 Create P.O.s, 304 Print 3 copies of P.O.s |
| 4 | After Member Meeting | 401 Set Meeting Attendance, 402 Update Orders locations/prices, 403 Import locations/prices (`record_purchases`) |
| 5 | After Breakfast | 501 Set Breakfast Stats, 502 Calc Consumed, 503 Calc Estimates |
| 6 | View/Edit Tables | 601–610: Items, Products, Inventory, Months, Inv_checklist, Orders, Order_stats, Month_stats, Steps, Notify |
| 7 | Print Forms | 701 Member Sign In(2), 702 Advance Ticket Sales, 703 Inv Check List |
| 8 | Other | 801 Save Database, 802 Est cost per meal, 803 git commit/push, 804 Exit, 805 Abort, 806 Run recalibrate |
| 9 | Special Events | 901 Acquisitions, 902 Items Used |

Tasks 1–5 are the left menu column; task 6 has `column_break=True`, so 6–9 are the right column (the menu
needs a 41-row terminal).

### Renumbering steps

Change these together:
- `actions.py`: the `Task(...)`/`Step(...)` ids, and any prereq ids that point at moved steps.
- The `Steps` table in `inv-order.csv`: renumber the rows' id and number, keeping state and last_run.
- The `Notify` table in `inv-order.csv`: its `step` column refers to step *numbers* (e.g. `2.E`, `4`, `~1`),
  and some messages mention task numbers.

## Deliberate choices (don't "fix")

- `last_month_update` (in `actions.py`) and the `Months` table class (in `tables.py`) are duplicated in
  `csv-beans` on purpose (Bruce's decision, 2026-11-29); the other shared step helpers live in
  `csv_app.action`.
- `Items.in_stock` scans all of Inventory per item; measured at 0.5 ms for 38 items × 556 rows, so no cache
  (`calc_estimates` inserts Inventory rows inside its per-item loop, which would make a cache easy to get wrong).
