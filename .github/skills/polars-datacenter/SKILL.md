---
name: polars-datacenter
description: >
  Work on the Polars + SQLContext + CSV data layer in ks/datacenter. Use when
  adding tables, queries, save/load functions, changing the schema, or
  migrating CSV files.
---

# polars-datacenter

- Tables are Polars DataFrames, queried through a `pl.SQLContext`, persisted as CSV in `data/csv/`. Check `ks/datacenter/ks_datacenter.py` (`default_tables`, `setup_db`) before changing a schema.
- **Schema change checklist**: (1) `default_tables` columns and defaults, (2) existing CSV in `data/csv/` (header and rows), (3) every query that names the column (`grep -rn "<column>" ks`), (4) UI code that builds a row dict for that table. Missing any one breaks startup (as happened with `session_id`).
- Ids are integers. Zero-padding is display only. Replace `str(x).rjust(3,'0')` patterns in the UI, not in the data.
- Queries returning one value: handle empty tables (`max()` returns null). Provide a default: first id = 1.
- Parameters in SQL: cast to the right type before formatting (`int(invoice_id)`). Text from users never goes into SQL strings unescaped.
- Write path: one function per table to save (`save_table_as_csv(tabname)`), called after each mutation. Don't write CSV from the UI.
- History without a project_id on every table: snapshot price and cost into the transactional row (`orders.product_price`, `orders.unit_cost`); keep `event_id` on `invoices` only. Ask before adding dimensions to other tables.
- Smoke check without GUI:
  `uv run python -c "from ks.datacenter.ks_datacenter import datacenter; print('ok')"` (adapt the import to the class name used in the file).
