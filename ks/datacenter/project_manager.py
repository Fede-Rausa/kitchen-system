"""Project lifecycle management: create, list, demo, delete and merge_projects."""

import json
from pathlib import Path
import re
import shutil
import polars as pl
from ks.datacenter.ks_datacenter import Datacenter, _atomic_write_csv
from ks.datacenter.ks_general_settings import ProjectSettings, VALID_SEPARATORS
from ks.datacenter.printer_engine import ensure_default_templates
from ks.datacenter.schema import (
    CORE_SCHEMA,
    TABLE_ORDER,
    export_schema_json,
    get_initial_tables,
    get_polars_schema,
)

_VALID_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _-]{0,63}$")


def validate_project_name(name: str) -> str:
    """Validate and normalize a project folder name. In: name (str). Out: stripped name (str)."""
    cleaned = name.strip()
    if not _VALID_NAME_RE.match(cleaned):
        raise ValueError(f"Invalid project name: '{name}'")
    return cleaned


def list_projects(base_dir: Path | str) -> list[str]:
    """List valid project names inside the projects base directory. In: base_dir (Path|str). Out: sorted list[str]."""
    root = Path(base_dir)
    if not root.exists():
        return []
    projects = []
    for entry in sorted(root.iterdir()):
        if entry.is_dir() and (entry / "csv").is_dir() and (entry / "json").is_dir():
            projects.append(entry.name)
    return projects


def _init_project_dirs(project_dir: Path) -> None:
    """Create the standard subfolder layout for a project. In: project_dir (Path). Out: None (creates directories)."""
    for sub in (
        "csv",
        "csv_derived",
        "json/receipts_templates",
        "json/voucher_templates",
        "notes",
        "PowerBI",
    ):
        (project_dir / sub).mkdir(parents=True, exist_ok=True)


def _write_default_json_files(project_dir: Path, separator: str, merged: bool = False) -> None:
    """Create initial JSON config and metadata files for a project. In: project_dir (Path), separator (str), merged (bool). Out: None (writes JSON files)."""
    ProjectSettings(project_dir, default_separator=separator)
    export_schema_json(project_dir / "json" / "schema.json", merged=merged)
    for filename in ("saved_queries.json", "saved_plots.json"):
        path = project_dir / "json" / filename
        if not path.exists():
            with open(path, "w", encoding="utf-8") as f:
                json.dump([], f, indent=2)


def create_project(
    base_dir: Path | str,
    name: str,
    separator: str = ";",
    demo: bool = False,
) -> Path:
    """Create a new empty or demo project folder. In: base_dir (Path|str), name (str), separator (str), demo (bool). Out: project Path."""
    clean_name = validate_project_name(name)
    sep = separator if separator in VALID_SEPARATORS else ";"
    project_dir = Path(base_dir) / clean_name
    if project_dir.exists():
        raise FileExistsError(f"Project '{clean_name}' already exists.")

    _init_project_dirs(project_dir)
    _write_default_json_files(project_dir, separator=sep, merged=False)
    ensure_default_templates(project_dir)
    tables = get_initial_tables(demo=demo)
    for table_name, df in tables.items():
        _atomic_write_csv(df, project_dir / "csv" / f"{table_name}.csv", sep)
    return project_dir


def delete_project(base_dir: Path | str, name: str) -> None:
    """Delete an existing project folder from disk. In: base_dir (Path|str), name (str). Out: None (removes folder)."""
    clean_name = validate_project_name(name)
    project_dir = Path(base_dir) / clean_name
    if not project_dir.exists():
        raise FileNotFoundError(f"Project '{clean_name}' does not exist.")
    shutil.rmtree(project_dir)


def _load_source_projects_table(
    src_dc: Datacenter,
    src_name: str,
    next_proj_id: int,
) -> tuple[list[dict], dict[int, int], int]:
    """Collect project_id mappings for one source project (normal or already merged). In: src_dc (Datacenter), src_name (str), next_proj_id (int). Out: (rows, old_to_new_proj_id, updated next_proj_id)."""
    rows = []
    proj_map: dict[int, int] = {}
    if src_dc.is_merged and "projects" in src_dc.database:
        for row in src_dc.database["projects"].to_dicts():
            old_pid = int(row["project_id"])
            proj_map[old_pid] = next_proj_id
            rows.append({"project_id": next_proj_id, "project_name": row["project_name"]})
            next_proj_id += 1
    else:
        proj_map[1] = next_proj_id
        rows.append({"project_id": next_proj_id, "project_name": src_name})
        next_proj_id += 1
    return rows, proj_map, next_proj_id


def merge_projects(
    base_dir: Path | str,
    source_names: list[str],
    target_name: str,
    separator: str = ";",
) -> Path:
    """Merge 2+ projects into a new project with sequential integer PK/FK remapping. In: base_dir (Path|str), source_names (list[str]), target_name (str), separator (str). Out: merged project Path."""
    if len(source_names) < 2:
        raise ValueError("At least 2 source projects are required for merge.")
    clean_target = validate_project_name(target_name)
    root = Path(base_dir)
    target_dir = root / clean_target
    if target_dir.exists():
        raise FileExistsError(f"Project '{clean_target}' already exists.")

    sep = separator if separator in VALID_SEPARATORS else ";"
    sources: list[tuple[str, Datacenter]] = []
    for src_name in source_names:
        src_dir = root / src_name
        if not src_dir.exists():
            raise FileNotFoundError(f"Source project '{src_name}' not found.")
        src_settings = ProjectSettings(src_dir)
        sources.append((src_name, Datacenter(src_dir, separator=src_settings.get("csv_separator", ";"))))

    projects_rows: list[dict] = []
    project_id_maps: dict[str, dict[int, int]] = {}
    next_proj_id = 1
    for src_name, src_dc in sources:
        p_rows, p_map, next_proj_id = _load_source_projects_table(src_dc, src_name, next_proj_id)
        projects_rows.extend(p_rows)
        project_id_maps[src_name] = p_map

    # id_maps[src_name][table_name][old_pk] = new_pk
    id_maps: dict[str, dict[str, dict[int, int]]] = {name: {} for name, _ in sources}
    merged_tables: dict[str, pl.DataFrame] = {}

    for table_name in TABLE_ORDER:
        spec = CORE_SCHEMA[table_name]
        pk_col = spec["pk"]
        fks = spec["fks"]
        next_pk = 1
        out_rows: list[dict] = []
        seen_uom_pairs: set[tuple[str, str]] = set()

        for src_name, src_dc in sources:
            id_maps[src_name][table_name] = {}
            df = src_dc.database[table_name]
            for row in df.to_dicts():
                if table_name == "uom_conversions":
                    pair = (str(row["from_uom"]), str(row["to_uom"]))
                    if pair in seen_uom_pairs:
                        continue
                    seen_uom_pairs.add(pair)
                old_pk = int(row[pk_col])
                new_pk = next_pk
                next_pk += 1
                id_maps[src_name][table_name][old_pk] = new_pk

                new_row = dict(row)
                new_row[pk_col] = new_pk
                for fk_col, (parent_table, _parent_pk) in fks.items():
                    old_fk = new_row.get(fk_col)
                    if old_fk is not None:
                        new_row[fk_col] = id_maps[src_name][parent_table][int(old_fk)]

                old_pid = int(row["project_id"]) if src_dc.is_merged and "project_id" in row else 1
                new_row["project_id"] = project_id_maps[src_name][old_pid]
                out_rows.append(new_row)

        schema = get_polars_schema(table_name, include_project_id=True)
        merged_tables[table_name] = pl.DataFrame(out_rows, schema=schema) if out_rows else pl.DataFrame(schema=schema)

    _init_project_dirs(target_dir)
    _write_default_json_files(target_dir, separator=sep, merged=True)
    ensure_default_templates(target_dir)
    projects_df = pl.DataFrame(projects_rows, schema=get_polars_schema("projects"))
    _atomic_write_csv(projects_df, target_dir / "csv" / "projects.csv", sep)
    for table_name, df in merged_tables.items():
        _atomic_write_csv(df, target_dir / "csv" / f"{table_name}.csv", sep)
    return target_dir
