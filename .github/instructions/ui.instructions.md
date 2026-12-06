---
applyTo: "ks/ui/**/*.py"
---
# UI scripts (ks/ui)
- Logic of each screen lives here. Follow the Function-First rules in `copilot-instructions.md`.
- Keep the `FLOW:` header comment of the module up to date.
- Split a screen into: (1) build functions that create widgets, (2) callback functions wired to `command=`, (3) pure helper functions with simple in/out.
- Read data through `self.parent.dc` (datacenter). Never read or write CSV files directly from the UI.
- Use `grid` with the existing `padding_x` / `padding_y` variables. Do not mix `pack` and `grid` in the same parent.
- Many scripts in one folder: suggest a domain subfolder, ask before moving files.
