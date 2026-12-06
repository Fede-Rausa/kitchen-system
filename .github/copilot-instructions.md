# Copilot Instructions

Behavioral guidelines to reduce common LLM coding mistakes, plus the architecture rules of this project.
**Tradeoff:** these bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding
**Don't assume. Don't hide confusion. Surface tradeoffs.**
- State assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First
**Minimum code that solves the problem. Nothing speculative.**
- No features, abstractions, "flexibility" or error handling beyond what was asked.
- If you write 200 lines and it could be 50, rewrite it.

## 3. Surgical Changes
**Touch only what you must. Clean up only your own mess.**
- Don't "improve" adjacent code, comments or formatting. Match existing style.
- Unrelated dead code: mention it, don't delete it.
- Remove imports/variables/functions that YOUR change made unused.
- Every changed line must trace to the user's request.

## 4. Goal-Driven Execution
**Define success criteria. Loop until verified.**
- "Fix the bug" -> reproduce it first, then make it pass.
- "Refactor X" -> same behavior before and after.
- For multi-step tasks, state a brief plan: `1. [step] -> verify: [check]`.

## 5. Function-First Code (project rule, high priority)

All code is built from many small, simple Python functions. The goal: anyone can
rebuild the logical flow of every UI screen just by reading function names and docstrings.

**Every function** (module-level or method) gets a docstring with:
```python
def add_order_line(order, product_id, qty):
    """Add qty of a product to the order. In: order (dict), product_id (int), qty (int). Out: updated order (dict)."""
```
- First line = what it does, one sentence. Then `In:` and `Out:` (write `Out: None` for side effects only, and say which side effect).
- Inputs and outputs must be simple and named clearly: prefer int/str/float/list/dict/polars DataFrame. No hidden inputs read from globals or other widgets inside a "logic" function.
- One function = one job. Aim for under ~25 lines. If it needs "and" in its description, split it.
- A function either computes and returns (pure), or changes the UI/data (side effect). Avoid both in the same function.
- Widget callbacks (`command=`) are thin: read widgets -> call logic functions -> write widgets.
- `__init__` of a widget class only builds widgets and binds callbacks. No data logic inside it.

**You MAY, without asking:** add new functions and methods, split long functions, add docstrings to functions you touch.
**You MUST ask before:** creating a new class, moving/renaming/deleting a file or folder, changing a public function signature used elsewhere, adding a dependency.

**Module header.** Each `ks/ui/*.py` file starts with a short `FLOW:` comment listing the main chain from user action to result, e.g.
`FLOW: confirm_button -> confirm_invoice -> get_invoice -> dc.save_invoice -> clear_invoice`.
Keep it in sync when you change the chain.

## 6. Project Layout

- `ks/ui/` - core of the app: screen logic and customtkinter widgets. May be split into domain subfolders (e.g. `cassa/`, `products/`, `notes/`); propose the split, don't do it unasked.
- `ks/datacenter/` - database helpers only (Polars/CSV/SQL). No customtkinter imports here.
- `ks/ctk_items/` - reusable complex customtkinter widget classes shared by several screens. A widget used by one screen only stays in `ks/ui/`.
- Dependency direction: `ui -> datacenter`, `ui -> ctk_items`. Never `datacenter -> ui`, never `ctk_items -> datacenter`.
- Scoped details live in `.github/instructions/*.instructions.md`; workflows live in `.github/skills/`.

## 7. Verify

- No GUI available in checks: `uv run python -m compileall -q ks ks_main.py`.
- Logic and datacenter functions are tested with pytest (see skill `pytest-no-gui`).
- After editing, run the function map (skill `function-flow`) and fix missing docstrings in code you touched.

---
**These guidelines are working if:** diffs stay small, new code arrives as small documented functions, and clarifying questions come before mistakes.
