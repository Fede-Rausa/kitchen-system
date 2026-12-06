---
applyTo: "ks/datacenter/**/*.py"
---
# Datacenter (ks/datacenter)
- Helpers for database logic only. No customtkinter or tkinter imports.
- One function per query or operation. Name it by the result: `get_invoice_ids`, `next_invoice_id`, `save_invoice`.
- Input and output are plain values, lists, dicts or Polars DataFrames. Document both in the docstring (`In:` / `Out:`).
- Ids are integers in the data. Format them for display (e.g. zero padding) in the UI, not here.
- Never build SQL by f-string from free user text; validate or cast ids with `int()` first.
- Persisting to CSV goes through one write function per table, not scattered `write_csv` calls.
