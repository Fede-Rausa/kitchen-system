"""Polars + CSV data engine implementing the ks_schema.dbml v2 contract."""

from datetime import date, time
import os
from pathlib import Path
import re
import polars as pl
from ks.datacenter.schema import (
    CORE_SCHEMA,
    ENUMS,
    PROJECTS_TABLE_SCHEMA,
    TABLE_ORDER,
    get_empty_dataframe,
    get_polars_schema,
)

_FORBIDDEN_SQL_RE = re.compile(
    r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|CREATE|REPLACE)\b",
    re.IGNORECASE,
)


def _coerce_value(value, kind: str, is_money: bool):
    """Coerce a Python value to the target schema type. In: value (Any), kind (str), is_money (bool). Out: coerced value."""
    if value is None or value == "":
        return None
    if kind == "int":
        return int(value)
    if kind == "float":
        num = float(value)
        return round(num, 2) if is_money else num
    if kind == "bool":
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "y", "on"}
        return bool(value)
    if kind == "date":
        return value if isinstance(value, date) else date.fromisoformat(str(value))
    if kind == "time":
        return value if isinstance(value, time) else time.fromisoformat(str(value))
    return str(value)


def _atomic_write_csv(df: pl.DataFrame, path: Path, separator: str) -> None:
    """Write a DataFrame to CSV atomically via temp file + replace. In: df (pl.DataFrame), path (Path), separator (str). Out: None (writes file)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    df.write_csv(tmp_path, separator=separator)
    os.replace(tmp_path, path)


class Datacenter:
    """Project-scoped Polars/CSV database with PK/FK validation and atomic writes."""

    def __init__(self, project_dir: Path | str, separator: str = ";"):
        """Initialize the datacenter for a project folder. In: project_dir (Path|str), separator (str). Out: None (loads CSV tables)."""
        self.project_dir = Path(project_dir)
        self.csv_dir = self.project_dir / "csv"
        self.derived_dir = self.project_dir / "csv_derived"
        self.separator = separator
        self.database: dict[str, pl.DataFrame] = {}
        self.derived_tables: dict[str, pl.DataFrame] = {}
        self.is_merged = (self.csv_dir / "projects.csv").exists()
        self.setup_db()
        self.load_all_tables()

    def setup_db(self) -> None:
        """Ensure csv/ and csv_derived/ directories and empty core CSVs exist. In: none. Out: None (creates missing files)."""
        self.csv_dir.mkdir(parents=True, exist_ok=True)
        self.derived_dir.mkdir(parents=True, exist_ok=True)
        for name in TABLE_ORDER:
            path = self.csv_dir / f"{name}.csv"
            if not path.exists():
                empty_df = get_empty_dataframe(name, include_project_id=self.is_merged)
                _atomic_write_csv(empty_df, path, self.separator)

    def load_all_tables(self) -> None:
        """Load all core and derived CSV tables into memory and refresh SQLContext. In: none. Out: None (populates self.database and self.ctx)."""
        self.database = {}
        if self.is_merged:
            self.database["projects"] = self._read_typed_csv(
                self.csv_dir / "projects.csv", get_polars_schema("projects")
            )
        for name in TABLE_ORDER:
            path = self.csv_dir / f"{name}.csv"
            schema = get_polars_schema(name, include_project_id=self.is_merged)
            self.database[name] = self._read_typed_csv(path, schema)
        self.derived_tables = {}
        for csv_path in sorted(self.derived_dir.glob("*.csv")):
            self.derived_tables[csv_path.stem] = pl.read_csv(csv_path, separator=self.separator)
        self.update_sql_context()

    def _read_typed_csv(self, path: Path, schema: dict[str, pl.DataType]) -> pl.DataFrame:
        """Read a CSV file enforcing Polars schema dtypes. In: path (Path), schema (dict). Out: pl.DataFrame."""
        if not path.exists() or path.stat().st_size == 0:
            return pl.DataFrame(schema=schema)
        df = pl.read_csv(path, separator=self.separator, schema_overrides=schema)
        if df.is_empty():
            return pl.DataFrame(schema=schema)
        return df.select(list(schema.keys()))

    def update_sql_context(self) -> None:
        """Rebuild the Polars SQLContext with all core and derived tables. In: none. Out: None (sets self.ctx)."""
        all_tables = {**self.database, **self.derived_tables}
        self.ctx = pl.SQLContext(**all_tables, eager=True)

    def save_table_as_csv(self, table_name: str) -> None:
        """Persist one core table atomically to CSV and refresh SQLContext. In: table_name (str). Out: None (writes CSV)."""
        path = self.csv_dir / f"{table_name}.csv"
        _atomic_write_csv(self.database[table_name], path, self.separator)
        self.update_sql_context()

    def next_id(self, table_name: str) -> int:
        """Return next free integer primary key (max + 1, or 1 if empty). In: table_name (str). Out: int."""
        spec = PROJECTS_TABLE_SCHEMA if table_name == "projects" else CORE_SCHEMA[table_name]
        pk = spec["pk"]
        df = self.database[table_name]
        if df.is_empty():
            return 1
        max_val = df.select(pl.col(pk).max()).item()
        return 1 if max_val is None else int(max_val) + 1

    def prepare_and_validate_row(
        self,
        table_name: str,
        row: dict,
        ignore_pk: int | None = None,
    ) -> dict:
        """Apply defaults, coerce types, round money and validate PK/FK/not-null/unique. In: table_name (str), row (dict), ignore_pk (int|None). Out: validated row (dict)."""
        spec = CORE_SCHEMA[table_name]
        pk_col = spec["pk"]
        prepared = {}
        for col, kind in spec["columns"].items():
            raw = row.get(col, spec["defaults"].get(col))
            if col == pk_col and raw is None:
                raw = self.next_id(table_name)
            prepared[col] = _coerce_value(raw, kind, is_money=(col in spec["money"]))
        if self.is_merged:
            prepared["project_id"] = _coerce_value(row.get("project_id", 1), "int", False)

        for col in spec["not_null"]:
            if prepared.get(col) is None:
                raise ValueError(f"{table_name}.{col} cannot be null")

        for enum_col, enum_name in spec.get("enums", {}).items():
            val = prepared.get(enum_col)
            allowed = ENUMS.get(enum_name, [])
            if val is not None and val not in allowed:
                raise ValueError(f"Invalid value '{val}' for {table_name}.{enum_col}; allowed: {allowed}")

        df = self.database[table_name]
        existing = df.filter(pl.col(pk_col) != ignore_pk) if ignore_pk is not None else df
        if not existing.is_empty():
            if prepared[pk_col] in existing[pk_col].to_list():
                raise ValueError(f"Duplicate PK {pk_col}={prepared[pk_col]} in {table_name}")
            for uniq_cols in spec["unique"]:
                cond = pl.all_horizontal([pl.col(c) == prepared[c] for c in uniq_cols])
                if not existing.filter(cond).is_empty():
                    raise ValueError(f"Duplicate unique key {uniq_cols} in {table_name}")

        for fk_col, (parent_table, parent_pk) in spec["fks"].items():
            fk_val = prepared.get(fk_col)
            if fk_val is not None:
                parent_ids = self.database[parent_table][parent_pk].to_list()
                if fk_val not in parent_ids:
                    raise ValueError(f"Invalid FK {table_name}.{fk_col}={fk_val} -> {parent_table}.{parent_pk}")

        return prepared

    def insert_row(self, table_name: str, row: dict, persist: bool = True) -> dict:
        """Validate and append a new row to a core table. In: table_name (str), row (dict), persist (bool). Out: inserted row (dict)."""
        prepared = self.prepare_and_validate_row(table_name, row)
        schema = get_polars_schema(table_name, include_project_id=self.is_merged)
        new_df = pl.DataFrame([prepared], schema=schema)
        self.database[table_name] = pl.concat([self.database[table_name], new_df], how="vertical")
        if persist:
            self.save_table_as_csv(table_name)
        return prepared

    def update_row_by_pk(self, table_name: str, pk_value: int, row: dict, persist: bool = True) -> dict:
        """Validate and replace an existing row by primary key. In: table_name (str), pk_value (int), row (dict), persist (bool). Out: updated row (dict)."""
        pk_col = CORE_SCHEMA[table_name]["pk"]
        pk_int = int(pk_value)
        row_with_pk = {**row, pk_col: pk_int}
        prepared = self.prepare_and_validate_row(table_name, row_with_pk, ignore_pk=pk_int)
        schema = get_polars_schema(table_name, include_project_id=self.is_merged)
        filtered = self.database[table_name].filter(pl.col(pk_col) != pk_int)
        updated_df = pl.DataFrame([prepared], schema=schema)
        self.database[table_name] = pl.concat([filtered, updated_df], how="vertical").sort(pk_col)
        if persist:
            self.save_table_as_csv(table_name)
        return prepared

    def set_active(self, table_name: str, pk_value: int, is_active: bool) -> None:
        """Soft-delete or reactivate a record via is_active. In: table_name (str), pk_value (int), is_active (bool). Out: None (updates table and CSV)."""
        pk_col = CORE_SCHEMA[table_name]["pk"]
        pk_int = int(pk_value)
        self.database[table_name] = self.database[table_name].with_columns(
            pl.when(pl.col(pk_col) == pk_int)
            .then(pl.lit(bool(is_active)))
            .otherwise(pl.col("is_active"))
            .alias("is_active")
        )
        self.save_table_as_csv(table_name)

    def is_referenced(self, table_name: str, pk_value: int) -> bool:
        """Check whether a row is referenced by any foreign key. In: table_name (str), pk_value (int). Out: bool."""
        pk_int = int(pk_value)
        for child_name, spec in CORE_SCHEMA.items():
            for fk_col, (parent_table, _parent_pk) in spec["fks"].items():
                if parent_table == table_name:
                    child_df = self.database[child_name]
                    if not child_df.filter(pl.col(fk_col) == pk_int).is_empty():
                        return True
        return False

    def delete_row_by_pk(self, table_name: str, pk_value: int) -> None:
        """Physically delete a row only if unreferenced by any FK. In: table_name (str), pk_value (int). Out: None (updates table and CSV)."""
        pk_int = int(pk_value)
        if self.is_referenced(table_name, pk_int):
            raise ValueError(f"Cannot delete {table_name}({pk_int}): referenced by child rows. Use set_active(False).")
        pk_col = CORE_SCHEMA[table_name]["pk"]
        self.database[table_name] = self.database[table_name].filter(pl.col(pk_col) != pk_int)
        self.save_table_as_csv(table_name)

    def save_invoice_atomic(
        self,
        invoice: dict,
        products_rows: list[dict],
        menu_rows: list[dict] | None = None,
        voucher_used_rows: list[dict] | None = None,
        voucher_sold_rows: list[dict] | None = None,
        update_invoice_id: int | None = None,
    ) -> int:
        """Atomically save an invoice and all its child order tables. In: invoice (dict), child row lists, update_invoice_id (int|None). Out: saved invoice_id (int)."""
        child_groups = {
            "orders_products": products_rows or [],
            "orders_menu_used": menu_rows or [],
            "orders_voucher_used": voucher_used_rows or [],
            "orders_voucher_sold": voucher_sold_rows or [],
        }
        affected = ["invoices", *child_groups.keys()]
        backup = {t: self.database[t].clone() for t in affected}

        try:
            if update_invoice_id is not None:
                inv_id = int(update_invoice_id)
                self.update_row_by_pk("invoices", inv_id, invoice, persist=False)
                for child_table in child_groups:
                    self.database[child_table] = self.database[child_table].filter(
                        pl.col("invoice_id") != inv_id
                    )
            else:
                saved_inv = self.insert_row("invoices", invoice, persist=False)
                inv_id = int(saved_inv["invoice_id"])

            for child_table, rows in child_groups.items():
                for row in rows:
                    self.insert_row(child_table, {**row, "invoice_id": inv_id}, persist=False)

            for t in affected:
                _atomic_write_csv(self.database[t], self.csv_dir / f"{t}.csv", self.separator)
            self.update_sql_context()
            return inv_id
        except Exception:
            for t, df in backup.items():
                self.database[t] = df
            self.update_sql_context()
            raise

    def delete_last_invoice(self) -> int | None:
        """Cascade-delete the invoice with the highest invoice_id, with best-effort CSV rollback on write failure. In: none. Out: deleted invoice_id (int) or None."""
        inv_df = self.database["invoices"]
        if inv_df.is_empty():
            return None
        last_id = int(inv_df.select(pl.col("invoice_id").max()).item())
        affected = [
            "orders_products",
            "orders_menu_used",
            "orders_voucher_used",
            "orders_voucher_sold",
            "invoices",
        ]
        backup = {t: self.database[t].clone() for t in affected}
        updated = {t: self.database[t].filter(pl.col("invoice_id") != last_id) for t in affected}

        touched: list[str] = []
        try:
            for t in affected:
                touched.append(t)
                _atomic_write_csv(updated[t], self.csv_dir / f"{t}.csv", self.separator)
            for t in affected:
                self.database[t] = updated[t]
            self.update_sql_context()
            return last_id
        except Exception as write_exc:
            for t in affected:
                self.database[t] = backup[t]
            self.update_sql_context()

            uncertain_files: list[str] = []
            for t in touched:
                try:
                    _atomic_write_csv(backup[t], self.csv_dir / f"{t}.csv", self.separator)
                except Exception as rb_exc:
                    uncertain_files.append(f"{t}.csv ({rb_exc})")

            if uncertain_files:
                raise RuntimeError(
                    f"Delete failed ({write_exc}); rollback incomplete, uncertain CSV files: {', '.join(uncertain_files)}"
                ) from write_exc
            raise

    def get_table_dicts(self, table_name: str, active_only: bool = False) -> list[dict]:
        """Return rows of a core table as a list of dicts. In: table_name (str), active_only (bool). Out: list[dict]."""
        df = self.database[table_name]
        if active_only and "is_active" in df.columns:
            df = df.filter(pl.col("is_active") == True)  # noqa: E712
        return df.to_dicts()

    def replace_child_rows(self, child_table: str, fk_col: str, fk_value: int, rows: list[dict]) -> None:
        """Atomically replace all child rows for a given parent FK. In: child_table (str), fk_col (str), fk_value (int), rows (list[dict]). Out: None (writes CSV)."""
        parent_id = int(fk_value)
        backup = self.database[child_table].clone()
        try:
            self.database[child_table] = self.database[child_table].filter(pl.col(fk_col) != parent_id)
            for row in rows:
                self.insert_row(child_table, {**row, fk_col: parent_id}, persist=False)
            self.save_table_as_csv(child_table)
        except Exception:
            self.database[child_table] = backup
            self.update_sql_context()
            raise

    def get_invoice_bundle(self, invoice_id: int) -> dict | None:
        """Fetch an invoice and all its 4 child order tables by id. In: invoice_id (int). Out: dict or None."""
        inv_id = int(invoice_id)
        inv_rows = self.database["invoices"].filter(pl.col("invoice_id") == inv_id).to_dicts()
        if not inv_rows:
            return None
        return {
            "invoice": inv_rows[0],
            "orders_products": self.database["orders_products"].filter(pl.col("invoice_id") == inv_id).to_dicts(),
            "orders_menu_used": self.database["orders_menu_used"].filter(pl.col("invoice_id") == inv_id).to_dicts(),
            "orders_voucher_used": self.database["orders_voucher_used"].filter(pl.col("invoice_id") == inv_id).to_dicts(),
            "orders_voucher_sold": self.database["orders_voucher_sold"].filter(pl.col("invoice_id") == inv_id).to_dicts(),
        }

    def compute_menu_prices(self, menu_id: int) -> dict[str, float]:
        """Compute base_price and final_price of a menu on the fly from menu_rules and products. In: menu_id (int). Out: dict with base_price, discount_amount, final_price."""
        mid = int(menu_id)
        menu_df = self.database["menu_discounts"].filter(pl.col("menu_id") == mid)
        if menu_df.is_empty():
            raise ValueError(f"Menu id {mid} not found.")
        discount = float(menu_df["discount_amount"].item(0))
        rules = self.database["menu_rules"].filter(pl.col("menu_id") == mid)
        if rules.is_empty():
            return {"base_price": 0.0, "discount_amount": round(discount, 2), "final_price": 0.0}
        joined = rules.join(self.database["products"].select(["prod_id", "prod_price"]), on="prod_id", how="left")
        base = float((joined["qty"] * joined["prod_price"]).sum())
        base = round(base, 2)
        final = max(0.0, round(base - discount, 2))
        return {"base_price": base, "discount_amount": round(discount, 2), "final_price": final}

    def execute_select(self, query: str) -> pl.DataFrame:
        """Execute a read-only SELECT SQL query via Polars SQLContext. In: query (str). Out: pl.DataFrame."""
        cleaned = query.strip()
        if not cleaned or not re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE):
            raise ValueError("Only SELECT / WITH queries are allowed.")
        if _FORBIDDEN_SQL_RE.search(cleaned):
            raise ValueError("Mutating SQL statements are forbidden in read-only mode.")
        return self.ctx.execute(cleaned)

    def get_all_table_names(self) -> list[str]:
        """Return all table names (core + derived). In: none. Out: list[str]."""
        return list(self.database.keys()) + list(self.derived_tables.keys())

    def get_derived_tables_info(self) -> dict[str, pl.DataFrame]:
        """Return derived tables dict. In: none. Out: dict[str, pl.DataFrame]."""
        return self.derived_tables
