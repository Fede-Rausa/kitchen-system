"""Runtime schema loader backed by docs/schema.json and demo dataset builder."""

from datetime import date, time
import json
from pathlib import Path
import polars as pl
from ks.datacenter.dbml_to_schema import DEFAULT_SCHEMA_JSON_PATH, generate_schema_json
from ks.datacenter.uom import get_default_uom_dataframe

DTYPE_MAP = {
    "int": pl.Int64,
    "float": pl.Float64,
    "text": pl.String,
    "bool": pl.Boolean,
    "date": pl.Date,
    "time": pl.Time,
}

PROJECTS_TABLE_SCHEMA = {
    "pk": "project_id",
    "columns": {"project_id": "int", "project_name": "text"},
    "not_null": ["project_id", "project_name"],
    "fks": {},
    "unique": [],
    "enums": {},
    "money": [],
    "defaults": {},
}


def load_core_schema(schema_path: Path | str = DEFAULT_SCHEMA_JSON_PATH) -> dict:
    """Load the machine-readable schema from docs/schema.json. In: schema_path (Path|str). Out: schema dict."""
    path = Path(schema_path)
    if not path.exists():
        return generate_schema_json(output_path=path)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


_SCHEMA_DATA = load_core_schema()
CORE_SCHEMA: dict[str, dict] = _SCHEMA_DATA["tables"]
TABLE_ORDER: list[str] = _SCHEMA_DATA["table_order"]
ENUMS: dict[str, list[str]] = _SCHEMA_DATA["enums"]
PAYMENT_METHODS: list[str] = list(ENUMS.get("payment_method", ["cash", "card", "voucher", "complimentary"]))


def get_polars_schema(table_name: str, include_project_id: bool = False) -> dict[str, pl.DataType]:
    """Build the Polars dtype mapping for a table. In: table_name (str), include_project_id (bool). Out: dict[str, pl.DataType]."""
    spec = PROJECTS_TABLE_SCHEMA if table_name == "projects" else CORE_SCHEMA[table_name]
    schema = {col: DTYPE_MAP[kind] for col, kind in spec["columns"].items()}
    if include_project_id and table_name != "projects":
        schema["project_id"] = pl.Int64
    return schema


def get_empty_dataframe(table_name: str, include_project_id: bool = False) -> pl.DataFrame:
    """Create an empty Polars DataFrame matching a table schema. In: table_name (str), include_project_id (bool). Out: pl.DataFrame."""
    return pl.DataFrame(schema=get_polars_schema(table_name, include_project_id=include_project_id))


def export_schema_json(output_path: Path | str, merged: bool = False) -> None:
    """Write a project's json/schema.json from docs/schema.json. In: output_path (Path|str), merged (bool). Out: None (writes JSON)."""
    payload = {
        "version": _SCHEMA_DATA["version"],
        "source": _SCHEMA_DATA["source"],
        "merged": merged,
        "enums": dict(ENUMS),
        "table_order": list(TABLE_ORDER),
        "tables": {},
    }
    if merged:
        payload["tables"]["projects"] = PROJECTS_TABLE_SCHEMA
    for name in TABLE_ORDER:
        spec = dict(CORE_SCHEMA[name])
        if merged:
            cols = dict(spec["columns"])
            cols["project_id"] = "int"
            spec["columns"] = cols
        payload["tables"][name] = spec
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write("\n")


def get_initial_tables(demo: bool = False) -> dict[str, pl.DataFrame]:
    """Return initial DataFrames for a new project (empty with UOM seeds, or full demo). In: demo (bool). Out: dict[str, pl.DataFrame]."""
    if demo:
        return get_demo_tables()
    tables = {name: get_empty_dataframe(name) for name in TABLE_ORDER}
    tables["uom_conversions"] = get_default_uom_dataframe()
    return tables


def _build_demo_sales() -> tuple[list[dict], list[dict], list[dict], list[dict], list[dict]]:
    """Build 20 coherent demo invoices and all child order tables. In: none. Out: (invoices, ord_prod, ord_menu, ord_v_used, ord_v_sold)."""
    prices = {1: 7.50, 2: 9.00, 3: 9.50, 4: 8.50, 6: 2.50, 7: 1.50, 8: 4.50, 9: 5.00, 10: 4.50}
    templates = [
        # (date, time, customer, payment, table, items[(pid, qty)], menus[(mid, qty, disc)], v_used, v_sold, spec_disc, as_voucher, notes)
        (date(2026, 8, 20), time(12, 10), "Mario Rossi", "cash", "01", [(1, 1), (6, 1)], [(1, 1, 1.50)], 0, 0, 0.0, False, ""),
        (date(2026, 8, 20), time(12, 25), "Giulia Bianchi", "card", "04", [(2, 1), (8, 1), (9, 1)], [(2, 1, 3.00)], 0, 0, 0.0, False, ""),
        (date(2026, 8, 20), time(12, 40), "Luca Verdi", "voucher", "02", [(3, 1), (7, 1)], [], 1, 0, 0.0, False, "Buono 5 euro"),
        (date(2026, 8, 20), time(13, 5), "Sara Neri", "card", "05", [(1, 2), (6, 2)], [(1, 2, 1.50)], 0, 1, 0.0, False, "Acquisto buono"),
        (date(2026, 8, 20), time(13, 20), "Staff Cucina", "complimentary", "Bancone", [(1, 2), (7, 2)], [], 0, 0, 0.0, True, "Pranzo staff"),
        (date(2026, 8, 20), time(19, 15), "Marco Polo", "cash", "03", [(4, 1), (7, 1), (10, 1)], [], 0, 0, 0.50, False, ""),
        (date(2026, 8, 20), time(19, 45), "Elena Conti", "card", "06", [(2, 2), (8, 2), (9, 1)], [(2, 1, 3.00)], 0, 0, 0.0, False, ""),
        (date(2026, 8, 21), time(12, 0), "Paolo Riva", "cash", "01", [(1, 1), (6, 1)], [(1, 1, 1.50)], 0, 0, 0.0, False, ""),
        (date(2026, 8, 21), time(12, 30), "Anna Mori", "card", "07", [(3, 2), (7, 2)], [], 0, 0, 0.0, False, ""),
        (date(2026, 8, 21), time(13, 10), "Davide Ferri", "voucher", "08", [(2, 1), (6, 1)], [], 1, 0, 0.0, False, ""),
        (date(2026, 8, 21), time(19, 0), "Chiara Gallo", "card", "02", [(4, 2), (8, 1), (10, 2)], [], 0, 2, 0.0, False, "2 buoni regalo"),
        (date(2026, 8, 21), time(19, 30), "Matteo Villa", "cash", "09", [(1, 3), (6, 3)], [(1, 3, 1.50)], 0, 0, 0.0, False, ""),
        (date(2026, 8, 21), time(20, 15), "Laura Serra", "card", "10", [(2, 1), (8, 1), (9, 1)], [(2, 1, 3.00)], 0, 0, 0.0, False, ""),
        (date(2026, 8, 21), time(20, 50), "Simone Sala", "cash", "Asporto", [(3, 1), (10, 1)], [], 0, 0, 0.0, False, ""),
        (date(2026, 8, 22), time(12, 15), "Federica Longo", "card", "01", [(1, 1), (6, 1), (9, 1)], [(1, 1, 1.50)], 0, 0, 0.0, False, ""),
        (date(2026, 8, 22), time(12, 45), "Andrea Costa", "cash", "04", [(4, 1), (7, 1)], [], 0, 0, 0.0, False, ""),
        (date(2026, 8, 22), time(13, 30), "Marta Bruno", "voucher", "05", [(2, 1), (8, 1), (9, 1)], [(2, 1, 3.00)], 1, 0, 0.0, False, ""),
        (date(2026, 8, 22), time(19, 20), "Giorgio Testa", "card", "06", [(1, 2), (3, 1), (6, 2)], [(1, 2, 1.50)], 0, 0, 1.00, False, ""),
        (date(2026, 8, 22), time(20, 0), "Silvia Greco", "cash", "03", [(2, 2), (7, 2), (10, 1)], [], 0, 1, 0.0, False, ""),
        (date(2026, 8, 22), time(20, 40), "Nicola Marchetti", "card", "02", [(4, 1), (8, 2)], [], 0, 0, 0.0, False, ""),
    ]

    invoices, ord_prod, ord_menu, ord_v_used, ord_v_sold = [], [], [], [], []
    op_id, om_id, ovu_id, ovs_id = 1, 1, 1, 1

    for inv_id, item in enumerate(templates, start=1):
        d, tm, cust, pay, tbl, prods, menus, v_used, v_sold, spec_disc, as_v, notes = item
        prod_total = sum(prices[pid] * qty for pid, qty in prods)
        v_sold_total = 5.00 * v_sold
        base_price = round(prod_total + v_sold_total, 2)
        menu_disc = sum(qty * disc for _mid, qty, disc in menus)
        v_used_disc = 5.00 * v_used

        if as_v:
            total_discounts = base_price
            final_price = 0.00
        else:
            total_discounts = round(menu_disc + v_used_disc + spec_disc, 2)
            final_price = max(0.0, round(base_price - total_discounts, 2))

        invoices.append(
            {
                "invoice_id": inv_id,
                "base_price": base_price,
                "total_discounts": total_discounts,
                "final_price": final_price,
                "ts_date": d,
                "ts_time": tm,
                "order_as_voucher": as_v,
                "customer_name": cust,
                "payment_method": pay,
                "table_id": tbl,
                "notes": notes,
                "special_discount": spec_disc,
            }
        )
        for pid, qty in prods:
            ord_prod.append({"order_product_id": op_id, "invoice_id": inv_id, "prod_id": pid, "qty": qty, "unit_price": prices[pid]})
            op_id += 1
        for mid, qty, disc in menus:
            ord_menu.append({"order_menu_id": om_id, "invoice_id": inv_id, "menu_id": mid, "qty": qty, "unit_discount": disc})
            om_id += 1
        if v_used > 0:
            ord_v_used.append({"order_voucher_id": ovu_id, "invoice_id": inv_id, "voucher_id": 1, "qty": v_used, "voucher_value": 5.00})
            ovu_id += 1
        if v_sold > 0:
            ord_v_sold.append({"voucher_sold_id": ovs_id, "voucher_id": 1, "invoice_id": inv_id, "qty": v_sold, "unit_price": 5.00})
            ovs_id += 1

    return invoices, ord_prod, ord_menu, ord_v_used, ord_v_sold


def get_demo_tables() -> dict[str, pl.DataFrame]:
    """Generate the documented demo dataset across all 16 core tables. In: none. Out: dict[str, pl.DataFrame]."""
    invoices, ord_prod, ord_menu, ord_v_used, ord_v_sold = _build_demo_sales()
    demo_rows = {
        "categories": [
            {"cat_id": 1, "cat_name": "Pizza", "color": "#E74C3C", "is_active": True},
            {"cat_id": 2, "cat_name": "Bibite", "color": "#3498DB", "is_active": True},
            {"cat_id": 3, "cat_name": "Dolci", "color": "#F1C40F", "is_active": True},
        ],
        "products": [
            {"prod_id": 1, "prod_name": "Margherita", "prod_price": 7.50, "category_id": 1, "is_active": True},
            {"prod_id": 2, "prod_name": "Diavola", "prod_price": 9.00, "category_id": 1, "is_active": True},
            {"prod_id": 3, "prod_name": "Quattro Formaggi", "prod_price": 9.50, "category_id": 1, "is_active": True},
            {"prod_id": 4, "prod_name": "Vegetariana", "prod_price": 8.50, "category_id": 1, "is_active": True},
            {"prod_id": 5, "prod_name": "Pizza del Mese", "prod_price": 11.50, "category_id": 1, "is_active": False},
            {"prod_id": 6, "prod_name": "Coca Cola 33cl", "prod_price": 2.50, "category_id": 2, "is_active": True},
            {"prod_id": 7, "prod_name": "Acqua Naturale 50cl", "prod_price": 1.50, "category_id": 2, "is_active": True},
            {"prod_id": 8, "prod_name": "Birra Artigianale 33cl", "prod_price": 4.50, "category_id": 2, "is_active": True},
            {"prod_id": 9, "prod_name": "Tiramisù", "prod_price": 5.00, "category_id": 3, "is_active": True},
            {"prod_id": 10, "prod_name": "Panna Cotta", "prod_price": 4.50, "category_id": 3, "is_active": True},
        ],
        "menu_discounts": [
            {"menu_id": 1, "menu_name": "Menu Pizza + Bibita", "discount_amount": 1.50, "is_active": True},
            {"menu_id": 2, "menu_name": "Menu Completo", "discount_amount": 3.00, "is_active": True},
        ],
        "menu_rules": [
            {"rule_id": 1, "menu_id": 1, "prod_id": 1, "qty": 1},
            {"rule_id": 2, "menu_id": 1, "prod_id": 6, "qty": 1},
            {"rule_id": 3, "menu_id": 2, "prod_id": 2, "qty": 1},
            {"rule_id": 4, "menu_id": 2, "prod_id": 8, "qty": 1},
            {"rule_id": 5, "menu_id": 2, "prod_id": 9, "qty": 1},
        ],
        "voucher_types": [
            {
                "voucher_id": 1,
                "voucher_name": "Buono 5 Euro",
                "voucher_type": "custom",
                "menu_id": None,
                "prod_id": None,
                "category_id": None,
                "price": 5.00,
                "value": 5.00,
                "expiration_date": date(2027, 12, 31),
                "description": "Buono spesa fisso da 5 euro",
                "is_active": True,
                "printer_template": "default_voucher.json",
            },
        ],
        "ingredients": [
            {"ing_id": 1, "ing_name": "Impasto", "uom": "g", "unit_price": 0.01, "package_price": 10.00, "package_units": 1000.0, "is_active": True},
            {"ing_id": 2, "ing_name": "Pomodoro", "uom": "g", "unit_price": 0.006, "package_price": 6.00, "package_units": 1000.0, "is_active": True},
            {"ing_id": 3, "ing_name": "Mozzarella", "uom": "g", "unit_price": 0.015, "package_price": 15.00, "package_units": 1000.0, "is_active": True},
            {"ing_id": 4, "ing_name": "Salame Piccante", "uom": "g", "unit_price": 0.025, "package_price": 25.00, "package_units": 1000.0, "is_active": True},
            {"ing_id": 5, "ing_name": "Mascarpone", "uom": "g", "unit_price": 0.02, "package_price": 10.00, "package_units": 500.0, "is_active": True},
            {"ing_id": 6, "ing_name": "Caffè", "uom": "ml", "unit_price": 0.05, "package_price": 25.00, "package_units": 500.0, "is_active": True},
        ],
        "recipes": [
            {"recipe_id": 1, "prod_id": 1, "prod_qty": 1, "is_active": True},
            {"recipe_id": 2, "prod_id": 2, "prod_qty": 1, "is_active": True},
            {"recipe_id": 3, "prod_id": 9, "prod_qty": 1, "is_active": True},
        ],
        "ingredients_recipes": [
            {"rule_id": 1, "recipe_id": 1, "ing_id": 1, "ing_qty": 250.0, "ing_uom": "g"},
            {"rule_id": 2, "recipe_id": 1, "ing_id": 2, "ing_qty": 80.0, "ing_uom": "g"},
            {"rule_id": 3, "recipe_id": 1, "ing_id": 3, "ing_qty": 100.0, "ing_uom": "g"},
            {"rule_id": 4, "recipe_id": 2, "ing_id": 1, "ing_qty": 250.0, "ing_uom": "g"},
            {"rule_id": 5, "recipe_id": 2, "ing_id": 2, "ing_qty": 80.0, "ing_uom": "g"},
            {"rule_id": 6, "recipe_id": 2, "ing_id": 3, "ing_qty": 100.0, "ing_uom": "g"},
            {"rule_id": 7, "recipe_id": 2, "ing_id": 4, "ing_qty": 60.0, "ing_uom": "g"},
            {"rule_id": 8, "recipe_id": 3, "ing_id": 5, "ing_qty": 120.0, "ing_uom": "g"},
            {"rule_id": 9, "recipe_id": 3, "ing_id": 6, "ing_qty": 30.0, "ing_uom": "ml"},
        ],
        "expenses": [
            {"expense_id": 1, "expense_date": date(2026, 8, 19), "expense_amount": 85.00, "owner": "Cucina", "description": "Fornitura ingredienti pizze"},
            {"expense_id": 2, "expense_date": date(2026, 8, 19), "expense_amount": 35.00, "owner": "Cucina", "description": "Fornitura ingredienti dolci"},
        ],
        "ingredients_inventory": [
            {"item_id": 1, "expense_id": 1, "ing_id": 1, "ing_qty": 5.0, "ing_uom": "kg", "measurement_record_date": date(2026, 8, 19), "measurement_record_time": time(9, 0, 0), "is_active": True},
            {"item_id": 2, "expense_id": 1, "ing_id": 2, "ing_qty": 3.0, "ing_uom": "kg", "measurement_record_date": date(2026, 8, 19), "measurement_record_time": time(9, 0, 0), "is_active": True},
            {"item_id": 3, "expense_id": 2, "ing_id": 5, "ing_qty": 1.5, "ing_uom": "kg", "measurement_record_date": date(2026, 8, 19), "measurement_record_time": time(9, 30, 0), "is_active": True},
            {"item_id": 4, "expense_id": None, "ing_id": 1, "ing_qty": 1.2, "ing_uom": "kg", "measurement_record_date": date(2026, 8, 22), "measurement_record_time": time(23, 0, 0), "is_active": True},
        ],
        "invoices": invoices,
        "orders_products": ord_prod,
        "orders_menu_used": ord_menu,
        "orders_voucher_used": ord_v_used,
        "orders_voucher_sold": ord_v_sold,
    }

    result = {}
    for name in TABLE_ORDER:
        if name == "uom_conversions":
            result[name] = get_default_uom_dataframe()
            continue
        rows = demo_rows.get(name, [])
        schema = get_polars_schema(name)
        result[name] = pl.DataFrame(rows, schema=schema) if rows else get_empty_dataframe(name)
    return result
