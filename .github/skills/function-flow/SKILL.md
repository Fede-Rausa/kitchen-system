---
name: function-flow
description: >
  Write, document and audit small Python functions so the logical flow of each UI
  screen can be rebuilt from names and docstrings. Use when adding or refactoring
  functions in ks/ui, ks/datacenter or ks/ctk_items, when asked to "document the
  flow", "map the functions", or "split this function".
---

# function-flow

## Docstring format (every function)
```python
def next_invoice_id(self):
    """Return the next free invoice id. In: none. Out: int."""
```
Summary sentence, then `In:` (name (type) meaning) and `Out:` (type meaning, or `None` + the side effect).

## Writing a new function
1. Name it verb + object: `get_`, `set_`, `build_`, `on_` (callback), `save_`, `clear_`, `format_`.
2. Inputs are explicit arguments. No reading other widgets or globals inside logic functions.
3. One job, ~25 lines max. Pure functions return values; side-effect functions return `None` and say what they change.
4. A callback only reads widgets, calls logic functions, writes widgets.

## Refactoring a long function
1. Find blocks that have a comment or a blank line above them: each is a candidate function.
2. Extract with explicit in/out. Keep behavior identical.
3. Replace the block with the call. Do not change unrelated lines.

## FLOW header
Top of each `ks/ui/*.py`: `# FLOW: confirm_button -> confirm_invoice -> get_invoice -> dc.save_invoice -> clear_invoice`.
One line per user action. Update it when the chain changes.

## Audit
```
python .github/skills/function-flow/scripts/function_map.py ks/ui          # map of the screens
python .github/skills/function-flow/scripts/function_map.py ks --missing   # only undocumented functions
python .github/skills/function-flow/scripts/function_map.py ks --check     # exit 1 if any missing
```
Document only the functions you touched. Do not mass-edit untouched files unless asked.

## Describing a screen's flow
Use the map output: list user actions, then the function chain for each, with In/Out from the docstrings. Mark undocumented steps as unknown instead of guessing.
