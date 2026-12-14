"""Excel (.xlsx) export helper via Polars and xlsxwriter without mutating source CSVs."""

import os
from pathlib import Path
import re
import xlsxwriter

_INVALID_SHEET_RE = re.compile(r"[\[\]\*\?:/\\]")


def sanitize_excel_sheet_name(name: str, used: set[str]) -> str:
    """Sanitize a table name into a valid, unique <=31-char Excel worksheet name. In: name (str), used (set[str]). Out: unique sheet name (str)."""
    cleaned = _INVALID_SHEET_RE.sub("_", str(name).strip()) or "Sheet"
    base = cleaned[:31]
    candidate = base
    suffix = 2
    while candidate.lower() in {u.lower() for u in used}:
        tag = f"_{suffix}"
        candidate = f"{base[: 31 - len(tag)]}{tag}"
        suffix += 1
    used.add(candidate)
    return candidate


def list_exportable_tables(dc) -> dict[str, list[str]]:
    """Return available core and derived table names from a Datacenter. In: dc (Datacenter). Out: dict with 'core' and 'derived' lists."""
    return {
        "core": list(dc.database.keys()),
        "derived": sorted(dc.derived_tables.keys()),
    }


def export_tables_to_excel(dc, table_names: list[str], output_path: Path | str) -> dict:
    """Export selected core and derived tables to a single .xlsx workbook (one sheet per table). In: dc (Datacenter), table_names (list[str]), output_path (Path|str). Out: summary dict."""
    if not table_names:
        raise ValueError("Select at least one table to export.")

    all_tables = {**dc.database, **dc.derived_tables}
    missing = [name for name in table_names if name not in all_tables]
    if missing:
        raise ValueError(f"Unknown tables requested for export: {missing}")

    target = Path(output_path)
    if target.suffix.lower() != ".xlsx":
        target = target.with_suffix(".xlsx")
    target.parent.mkdir(parents=True, exist_ok=True)

    tmp_path = target.with_name(f".{target.stem}.tmp.xlsx")
    used_sheets: set[str] = set()
    sheet_map: dict[str, str] = {}

    try:
        with xlsxwriter.Workbook(str(tmp_path)) as workbook:
            for table_name in table_names:
                sheet_name = sanitize_excel_sheet_name(table_name, used_sheets)
                df = all_tables[table_name]
                df.write_excel(workbook=workbook, worksheet=sheet_name, autofit=True)
                sheet_map[table_name] = sheet_name
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise

    return {
        "path": str(target),
        "tables_exported": len(table_names),
        "sheets": sheet_map,
    }
