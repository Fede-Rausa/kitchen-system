---
name: ctk-ui
description: >
  Conventions for CustomTkinter screens in ks/ui and widgets in ks/ctk_items.
  Use when adding or changing widgets, layouts, callbacks, or reusable ui classes.
---

# ctk-ui

- Layout: `grid` with the file's `padding_x` / `padding_y`. Configure `grid_columnconfigure(..., weight=1)` on the parent for stretching. Do not mix `pack` and `grid` in one parent. `ks_main.py` is the only place using `pack` for the root container.
- Structure of a screen: `__init__` calls `build_*` methods (one per section: header, list, buttons). Each `build_*` only creates and places widgets.
- Callbacks: named methods (`on_confirm_click`), not lambdas longer than one call. A callback follows read widgets -> logic function -> write widgets.
- Data: `self.parent.dc` is the datacenter. Never import polars in UI code to query; add a datacenter function instead.
- Reusable widgets: expose `get()`, `set(value)`, `clear()`. Keep colors and fonts as arguments with defaults.
- Do not call widget methods from a datacenter function.
- Rebuilding: `ks_main.py` destroys and rebuilds all frames on color theme change. New screens must be added to `build_all` and `destroy_all`.
- `win32printing` is Windows only: keep printing code in one function so the rest runs on other systems.
- No GUI check available: `uv run python -m compileall -q ks ks_main.py`, then ask the user to test the screen on Windows and say which action to try.
