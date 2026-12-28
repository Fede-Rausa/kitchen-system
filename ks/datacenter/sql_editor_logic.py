"""SQL editor backend logic for calculated tables (views/saved queries)."""

import json
import os
from datetime import date, time
from pathlib import Path
import polars as pl


CALCULATED_CSV_DIR = "csv/calculated"
QUERIES_FILE = "sql_queries.json"


def get_calculated_dir(project_dir: Path) -> Path:
    """Return the calculated tables directory path. In: project_dir (Path). Out: Path."""
    return project_dir / CALCULATED_CSV_DIR


def get_queries_path(project_dir: Path) -> Path:
    """Return the SQL queries JSON file path. In: project_dir (Path). Out: Path."""
    return project_dir / QUERIES_FILE


def load_queries(project_dir: Path) -> list[dict]:
    """Load SQL queries from JSON file. In: project_dir (Path). Out: list[dict] with name/type/query."""
    path = get_queries_path(project_dir)
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_queries(project_dir: Path, queries: list[dict]) -> None:
    """Save SQL queries to JSON file. In: project_dir (Path), queries (list[dict]). Out: None."""
    path = get_queries_path(project_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(queries, f, indent=2, ensure_ascii=False)
        f.write("\n")


def get_default_views() -> list[dict]:
    """Return default view queries. In: none. Out: list[dict] with name/type/query."""
    return [
        {
            "name": "total_sales_by_day",
            "type": "view",
            "query": """
                SELECT 
                    ts_date as date,
                    COUNT(*) as order_count,
                    SUM(final_price) as total_sales
                FROM invoices
                GROUP BY ts_date
                ORDER BY ts_date DESC
            """
        },
        {
            "name": "sales_by_product",
            "type": "view",
            "query": """
                SELECT 
                    p.prod_name as product,
                    SUM(op.qty) as total_qty,
                    SUM(op.qty * op.unit_price) as total_revenue
                FROM orders_products op
                JOIN products p ON op.prod_id = p.prod_id
                GROUP BY p.prod_name
                ORDER BY total_revenue DESC
            """
        },
        {
            "name": "sales_by_category",
            "type": "view",
            "query": """
                SELECT 
                    c.cat_name as category,
                    SUM(op.qty) as total_qty,
                    SUM(op.qty * op.unit_price) as total_revenue
                FROM orders_products op
                JOIN products p ON op.prod_id = p.prod_id
                JOIN categories c ON p.category_id = c.cat_id
                GROUP BY c.cat_name
                ORDER BY total_revenue DESC
            """
        },
        {
            "name": "sales_by_payment_method",
            "type": "view",
            "query": """
                SELECT 
                    payment_method as payment_method,
                    COUNT(*) as order_count,
                    SUM(final_price) as total_sales
                FROM invoices
                GROUP BY payment_method
                ORDER BY total_sales DESC
            """
        },
        {
            "name": "top_customers",
            "type": "view",
            "query": """
                SELECT 
                    customer_name as customer,
                    COUNT(*) as order_count,
                    SUM(final_price) as total_spent
                FROM invoices
                GROUP BY customer_name
                ORDER BY total_spent DESC
                LIMIT 10
            """
        },
        {
            "name": "daily_product_counts",
            "type": "view",
            "query": """
                SELECT 
                    ts_date as date,
                    p.prod_name as product,
                    SUM(op.qty) as qty_sold
                FROM invoices i
                JOIN orders_products op ON i.invoice_id = op.invoice_id
                JOIN products p ON op.prod_id = p.prod_id
                GROUP BY ts_date, p.prod_name
                ORDER BY ts_date DESC, qty_sold DESC
            """
        },
    ]


def ensure_default_queries(project_dir: Path) -> None:
    """Create default queries file if it doesn't exist. In: project_dir (Path). Out: None."""
    path = get_queries_path(project_dir)
    if not path.exists():
        save_queries(project_dir, get_default_views())


def get_table_type(table_name: str, queries: list[dict]) -> str | None:
    """Return 'default', 'saved', or 'view' for a table. In: table_name (str), queries (list[dict]). Out: str|None."""
    for q in queries:
        if q["name"] == table_name:
            return q["type"]
    return None


def get_table_query(table_name: str, queries: list[dict]) -> str | None:
    """Return SQL query for a calculated table. In: table_name (str), queries (list[dict]). Out: str|None."""
    for q in queries:
        if q["name"] == table_name:
            return q["query"]
    return None


def execute_sql_query(dc, query: str) -> pl.DataFrame:
    """Execute a SELECT query using the datacenter's SQLContext. In: dc (Datacenter), query (str). Out: pl.DataFrame."""
    return dc.execute_select(query)


def get_table_row_count(dc, table_name: str) -> int:
    """Return the number of rows in a table. In: dc (Datacenter), table_name (str). Out: int."""
    df = dc.execute_select(f"SELECT COUNT(*) AS n FROM {table_name}")
    return int(df.row(0)[0])


def get_table_columns(dc, table_name: str) -> list[tuple[str, str]]:
    """Return (column name, dtype) pairs for a table. In: dc (Datacenter), table_name (str). Out: list[tuple[str, str]]."""
    df = dc.database.get(table_name)
    if df is None:
        df = dc.derived_tables.get(table_name)
    if df is None:
        return []
    return [(name, str(dtype)) for name, dtype in zip(df.columns, df.dtypes)]


def apply_row_limit(query: str, max_rows: int) -> str:
    """Append a LIMIT clause to a SELECT query if it has none. In: query (str), max_rows (int). Out: query (str)."""
    stripped = query.strip().rstrip(";")
    if "limit" in stripped.lower():
        return query
    return f"{stripped}\nLIMIT {max_rows};"


def create_calculated_table(
    dc,
    table_name: str,
    query_type: str,
    query: str,
    export_to_csv: bool = False,
) -> None:
    """Create a calculated table (view or saved) from a SQL query. In: dc, table_name (str), query_type (str), query (str), export_to_csv (bool). Out: None."""
    # Execute the query to get the result
    result_df = execute_sql_query(dc, query)
    
    # Store in derived_tables for immediate use
    dc.derived_tables[table_name] = result_df
    dc.update_sql_context()
    
    # If it's a saved table, also export to CSV
    if query_type == "saved" and export_to_csv:
        calc_dir = get_calculated_dir(dc.project_dir)
        calc_dir.mkdir(parents=True, exist_ok=True)
        csv_path = calc_dir / f"{table_name}.csv"
        result_df.write_csv(csv_path, separator=dc.separator)


def delete_calculated_table(dc, table_name: str) -> None:
    """Remove a calculated table from derived_tables. In: dc, table_name (str). Out: None."""
    if table_name in dc.derived_tables:
        del dc.derived_tables[table_name]
        dc.update_sql_context()


def save_calculated_table_csv(dc, table_name: str) -> None:
    """Export a derived table to CSV. In: dc, table_name (str). Out: None."""
    if table_name not in dc.derived_tables:
        raise ValueError(f"Table {table_name} not found in derived tables")
    
    calc_dir = get_calculated_dir(dc.project_dir)
    calc_dir.mkdir(parents=True, exist_ok=True)
    csv_path = calc_dir / f"{table_name}.csv"
    dc.derived_tables[table_name].write_csv(csv_path, separator=dc.separator)
