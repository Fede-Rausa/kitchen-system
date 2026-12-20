"""Parse the DBML text shipped inside the app and generate the machine-readable docs/schema.json."""

from collections import deque
import json
from pathlib import Path
import re

from ks.datacenter.ks_schema_dbml import KS_SCHEMA_DBML

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DBML_PATH = REPO_ROOT / "docs" / "ks_schema.dbml"
DEFAULT_SCHEMA_JSON_PATH = REPO_ROOT / "docs" / "schema.json"

_ENUM_HEADER_RE = re.compile(r"^Enum\s+(\w+)\s*\{")
_TABLE_HEADER_RE = re.compile(r"^Table\s+(\w+)\s*\{")
_REF_RE = re.compile(r"^Ref:\s*(\w+)\.(\w+)\s*[>-]\s*(\w+)\.(\w+)")
_COL_RE = re.compile(r"^(\w+)\s+(\w+)(?:\s*\[(.*)\])?$")
_INDEX_RE = re.compile(r"^\(([^)]+)\)\s*\[.*unique.*\]")
_DEFAULT_RE = re.compile(r"default:\s*('([^']*)'|\"([^\"]*)\"|([^\s,\]]+))")


def _strip_comment(line: str) -> str:
    """Remove trailing // comments outside single quotes. In: line (str). Out: cleaned line (str)."""
    in_quote = False
    for idx in range(len(line) - 1):
        if line[idx] == "'":
            in_quote = not in_quote
        elif not in_quote and line[idx : idx + 2] == "//":
            return line[:idx].strip()
    return line.strip()


def _parse_default(attrs: str, col_type: str):
    """Extract and coerce a DBML default value. In: attrs (str), col_type (str). Out: coerced default or None."""
    match = _DEFAULT_RE.search(attrs)
    if not match:
        return None
    if match.group(2) is not None:
        return match.group(2)
    if match.group(3) is not None:
        return match.group(3)
    raw = match.group(4)
    if col_type == "bool":
        return raw.lower() == "true"
    if col_type == "int":
        return int(raw)
    if col_type == "float":
        return float(raw)
    return raw


def _is_money_column(table_name: str, col_name: str, col_type: str) -> bool:
    """Decide whether a float column should be rounded to 2 decimals. In: table_name (str), col_name (str), col_type (str). Out: bool."""
    if col_type != "float":
        return False
    if table_name == "ingredients" and col_name == "unit_price":
        return False
    return any(tok in col_name for tok in ("price", "discount", "value", "amount"))


def _topological_sort(tables: dict[str, dict]) -> list[str]:
    """Compute parent-before-child table order from FK dependencies. In: tables (dict). Out: list[str]."""
    in_degree = {t: 0 for t in tables}
    children: dict[str, list[str]] = {t: [] for t in tables}
    for table_name, spec in tables.items():
        parents = {parent for parent, _pk in spec["fks"].values() if parent != table_name}
        in_degree[table_name] = len(parents)
        for parent in parents:
            children[parent].append(table_name)

    queue = deque(sorted(t for t, deg in in_degree.items() if deg == 0))
    order: list[str] = []
    while queue:
        current = queue.popleft()
        order.append(current)
        for child in sorted(children[current]):
            in_degree[child] -= 1
            if in_degree[child] == 0:
                queue.append(child)
    if len(order) != len(tables):
        raise ValueError("Cyclic foreign key dependency detected in DBML.")
    return order


def parse_dbml(dbml_text: str) -> dict:
    """Parse DBML text into a structured schema dictionary. In: dbml_text (str). Out: schema dict."""
    enums: dict[str, list[str]] = {}
    tables: dict[str, dict] = {}
    refs: list[tuple[str, str, str, str]] = []

    mode: str | None = None
    current_name: str | None = None
    in_indexes = False

    for raw_line in dbml_text.splitlines():
        line = _strip_comment(raw_line)
        if not line:
            continue

        if mode is None:
            if m := _ENUM_HEADER_RE.match(line):
                mode, current_name = "enum", m.group(1)
                enums[current_name] = []
            elif m := _TABLE_HEADER_RE.match(line):
                mode, current_name = "table", m.group(1)
                tables[current_name] = {
                    "pk": None,
                    "columns": {},
                    "not_null": [],
                    "fks": {},
                    "unique": [],
                    "enums": {},
                    "money": [],
                    "defaults": {},
                }
            elif m := _REF_RE.match(line):
                refs.append((m.group(1), m.group(2), m.group(3), m.group(4)))
            continue

        if line == "}":
            if in_indexes:
                in_indexes = False
            else:
                mode, current_name = None, None
            continue

        if mode == "enum" and current_name is not None:
            val = line.split()[0].strip("'\"")
            enums[current_name].append(val)
        elif mode == "table" and current_name is not None:
            if line.startswith("indexes") and "{" in line:
                in_indexes = True
                continue
            if in_indexes:
                if m := _INDEX_RE.match(line):
                    cols = [c.strip() for c in m.group(1).split(",")]
                    tables[current_name]["unique"].append(cols)
                continue
            if m := _COL_RE.match(line):
                col_name, raw_type, attrs = m.group(1), m.group(2), m.group(3) or ""
                spec = tables[current_name]
                if raw_type in enums:
                    col_type = "text"
                    spec["enums"][col_name] = raw_type
                else:
                    col_type = raw_type
                spec["columns"][col_name] = col_type
                if re.search(r"\bpk\b", attrs):
                    spec["pk"] = col_name
                    spec["not_null"].append(col_name)
                if re.search(r"\bnot null\b", attrs) and col_name not in spec["not_null"]:
                    spec["not_null"].append(col_name)
                if re.search(r"\bunique\b", attrs):
                    spec["unique"].append([col_name])
                if _is_money_column(current_name, col_name, col_type):
                    spec["money"].append(col_name)
                default_val = _parse_default(attrs, col_type)
                if default_val is not None:
                    spec["defaults"][col_name] = default_val

    for child_t, child_c, parent_t, parent_c in refs:
        tables[child_t]["fks"][child_c] = [parent_t, parent_c]

    return {
        "version": "2.0",
        "source": "docs/ks_schema.dbml",
        "enums": enums,
        "table_order": _topological_sort(tables),
        "tables": tables,
    }


def generate_schema_json(
    dbml_text: str = KS_SCHEMA_DBML,
    output_path: Path | str = DEFAULT_SCHEMA_JSON_PATH,
) -> dict:
    """Parse embedded DBML text and write docs/schema.json. In: dbml_text (str), output_path (Path|str). Out: schema dict."""
    schema = parse_dbml(dbml_text)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return schema


if __name__ == "__main__":
    data = generate_schema_json()
    print(f"Generated {DEFAULT_SCHEMA_JSON_PATH} ({len(data['tables'])} tables, {len(data['enums'])} enums).")
