---
name: pytest-no-gui
description: >
  Add and run pytest tests for datacenter functions and pure logic helpers, without
  opening the customtkinter GUI. Use when fixing a bug, adding a datacenter
  function, or when asked to verify behavior.
---

# pytest-no-gui

The project has no tests yet. Add them only for code you change.

## Setup (ask before adding the dependency)
`uv add --dev pytest` then `uv run pytest -q`. Tests go in `tests/`, files `test_<module>.py`.

## What to test
- `ks/datacenter/*`: build the datacenter on a temporary folder (`tmp_path`), never on `data/csv/`.
- Pure helpers extracted from ui code (formatting, totals, validation). This is why logic functions take plain inputs.
- Do not instantiate `ctk.CTk` in tests.

## Pattern
```python
def test_next_invoice_id_on_empty_table(tmp_path):
    dc = make_datacenter(tmp_path)      # helper in tests/conftest.py, writes default tables to tmp_path
    assert dc.next_invoice_id() == 1
```
Write the failing test first for bugs: reproduce, fix, show it passes.

## Report
Say the exact command run and the pass/fail count. If a test could not run (missing dependency, Windows-only import), say so; don't claim it passed.
