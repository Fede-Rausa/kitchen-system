---
name: kitchen-system
description: >
  Work effectively on the Kitchen System Python desktop app. Use when changing
  its CustomTkinter UI, Polars/CSV data layer, product management, invoices,
  orders, or when running and validating the application.
---

# Kitchen System

## Run the application

- The project uses Python 3.13.5 and `uv`. From this project directory:
  - Create/update the environment: `uv sync`
  - Run the desktop app: `uv run python ks_main.py`
- The virtual environment is at `.venv`; activate it only when a shell command does not use `uv`.
- The app is Windows-oriented and uses CustomTkinter plus Windows printing components. Test GUI changes on Windows.

## Tests and lint

- There is no test suite or test-runner configuration in this project.
- There is no configured formatter or linter.
- For a focused smoke check, compile the Python sources without starting the GUI:
  `uv run python -m compileall -q ks ks_main.py`
- There is no single-test command until a test framework and test files are added.

