---
applyTo: "ks/ctk_items/**/*.py"
---
# Reusable widgets (ks/ctk_items)
- Only generic widgets reused in 2+ screens. No business logic, no datacenter access.
- Public interface = few clearly named methods (`get`, `set`, `clear`, `refresh`). Document each with `In:` / `Out:`.
- Values come in through the constructor or `set`, and go out through `get` or a `command` callback. No reaching into parent widgets.
- New widget class = ask for permission first. Adding methods to an existing one is fine.
