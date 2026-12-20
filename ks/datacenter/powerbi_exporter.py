"""Power BI sales report project generation from a Kitchen System project."""

import json
from pathlib import Path
import tempfile
import uuid

from ks.datacenter.ks_general_settings import VALID_SEPARATORS
from ks.datacenter.schema import CORE_SCHEMA, TABLE_ORDER

_POWER_BI_TYPES = {
    "int": "int64",
    "float": "double",
    "text": "string",
    "bool": "boolean",
    "date": "dateTime",
    "time": "string",
}
_POWER_QUERY_TYPES = {
    "int": "Int64.Type",
    "float": "type number",
    "text": "type text",
    "bool": "type logical",
    "date": "type date",
    "time": "type text",
}


def export_powerbi_sales_report(project_dir: Path | str, csv_separator: str = ";") -> Path:
    """Create a Power BI sales report linked to a project's core CSVs. In: project_dir (Path|str), csv_separator (str). Out: created .pbip file path."""
    project_root = Path(project_dir).resolve()
    csv_dir = project_root / "csv"
    _validate_export_inputs(csv_dir, csv_separator)
    output_root = project_root / "PowerBI"
    output_root.mkdir(parents=True, exist_ok=True)
    return _create_powerbi_package(output_root, csv_dir, csv_separator)


def _validate_export_inputs(csv_dir: Path, csv_separator: str) -> None:
    """Validate core CSV files and separator before export. In: csv_dir (Path), csv_separator (str). Out: None or raises."""
    if not csv_dir.is_dir():
        raise FileNotFoundError(f"Project CSV folder not found: {csv_dir}")
    missing = [name for name in TABLE_ORDER if not (csv_dir / f"{name}.csv").is_file()]
    if missing:
        raise FileNotFoundError(f"Project is missing core CSV files: {', '.join(missing)}")
    if csv_separator not in VALID_SEPARATORS:
        raise ValueError(f"Unsupported CSV separator: {csv_separator!r}")


def _create_powerbi_package(output_root: Path, csv_dir: Path, csv_separator: str) -> Path:
    """Create the next available PBIP package without overwriting existing exports. In: output_root (Path), csv_dir (Path), csv_separator (str). Out: created .pbip file path."""
    suffix = 1
    while True:
        stem = "KitchenSystemSales" if suffix == 1 else f"KitchenSystemSales_{suffix}"
        target = output_root / stem
        if target.exists():
            suffix += 1
            continue
        with tempfile.TemporaryDirectory(prefix=".powerbi-", dir=output_root) as temporary:
            temp_root = Path(temporary)
            _write_powerbi_project(temp_root, stem, csv_dir, csv_separator)
            try:
                temp_root.rename(target)
            except FileExistsError:
                suffix += 1
                continue
            return target / f"{stem}.pbip"


def _write_powerbi_project(
    output_dir: Path,
    stem: str,
    csv_dir: Path,
    csv_separator: str,
) -> None:
    """Write all PBIP report and semantic model files. In: output_dir (Path), stem (str), csv_dir (Path), csv_separator (str). Out: None (writes a report project)."""
    _write_pbip_entrypoint(output_dir, stem)
    _write_semantic_model(output_dir, stem, csv_dir, csv_separator)
    _write_report_bundle(output_dir, stem)


def _write_pbip_entrypoint(output_dir: Path, stem: str) -> None:
    """Write the PBIP pointer file. In: output_dir (Path), stem (str). Out: None (writes the .pbip file)."""
    _write_json(
        output_dir / f"{stem}.pbip",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
            "version": "1.0",
            "artifacts": [{"report": {"path": f"{stem}.Report"}}],
            "settings": {"enableAutoRecovery": True},
        },
    )


def _write_semantic_model(output_dir: Path, stem: str, csv_dir: Path, csv_separator: str) -> None:
    """Write PBISM and TMSL model files. In: output_dir (Path), stem (str), csv_dir (Path), csv_separator (str). Out: None (writes model files)."""
    model_dir = output_dir / f"{stem}.SemanticModel"
    model_dir.mkdir()
    _write_json(model_dir / "definition.pbism", {"version": "4.0", "settings": {"qnaEnabled": False}})
    _write_json(model_dir / "model.bim", _build_powerbi_model(csv_dir, csv_separator))


def _write_report_bundle(output_dir: Path, stem: str) -> None:
    """Write the PBIR report files. In: output_dir (Path), stem (str). Out: None (writes report files)."""
    report_dir = output_dir / f"{stem}.Report"
    report_definition = report_dir / "definition"
    visual_dir = report_definition / "pages" / "sales_overview" / "visuals"
    visual_dir.mkdir(parents=True)
    _write_json(
        report_dir / "definition.pbir",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": f"../{stem}.SemanticModel"}},
        },
    )
    _write_sales_report(report_definition, visual_dir)


def _build_powerbi_model(csv_dir: Path, csv_separator: str) -> dict:
    """Build the TMSL model with schema-driven tables and relationships. In: csv_dir (Path), csv_separator (str). Out: model.bim content (dict)."""
    tables = [
        _build_powerbi_table(name, CORE_SCHEMA[name])
        for name in TABLE_ORDER
    ]
    return {
        "compatibilityLevel": 1600,
        "model": {
            "culture": "en-US",
            "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "sourceQueryCulture": "en-US",
            "expressions": _build_power_query_parameters(str(csv_dir.resolve()) + "\\", csv_separator),
            "relationships": _build_powerbi_relationships(),
            "tables": tables,
        },
    }


def _build_powerbi_relationships() -> list[dict]:
    """Build model relationships from foreign keys in the core schema. In: none. Out: TMSL relationships (list[dict])."""
    relationships = []
    for table_name in TABLE_ORDER:
        for column, (parent_table, parent_column) in CORE_SCHEMA[table_name]["fks"].items():
            relationship = {
                "name": f"rel_{table_name}_{column}",
                "fromTable": table_name,
                "fromColumn": column,
                "toTable": parent_table,
                "toColumn": parent_column,
                "fromCardinality": "many",
                "toCardinality": "one",
                "crossFilteringBehavior": "oneDirection",
            }
            if table_name == "voucher_types" and column == "prod_id":
                relationship["isActive"] = False
            relationships.append(relationship)
    return relationships


def _build_power_query_parameters(csv_folder: str, csv_separator: str) -> list[dict]:
    """Build CSV folder and delimiter parameters. In: csv_folder (str), csv_separator (str). Out: TMSL expressions (list[dict])."""
    return [
        _build_parameter("ProjectCsvFolder", _m_string_literal(csv_folder)),
        _build_parameter("CsvSeparator", _m_string_literal("#(tab)" if csv_separator == "\t" else csv_separator)),
    ]


def _build_powerbi_table(name: str, table_schema: dict) -> dict:
    """Build a Power BI table and CSV partition from one schema entry. In: name (str), table_schema (dict). Out: TMSL table definition (dict)."""
    table = {
        "name": name,
        "lineageTag": str(uuid.uuid4()),
        "columns": _build_powerbi_columns(table_schema["columns"]),
        "partitions": [_build_powerbi_partition(name, table_schema["columns"])],
    }
    if name == "invoices":
        table["measures"] = _invoice_measures()
    elif name == "orders_products":
        table["measures"] = [
            {
                "name": "Valore articoli venduti",
                "expression": "SUMX('orders_products', 'orders_products'[qty] * 'orders_products'[unit_price])",
                "formatString": "#,##0.00",
                "lineageTag": str(uuid.uuid4()),
            }
        ]
    return table


def _build_powerbi_columns(columns: dict[str, str]) -> list[dict]:
    """Build typed model columns from schema columns. In: columns (dict[str,str]). Out: TMSL column definitions (list[dict])."""
    return [
        {
            "name": column,
            "dataType": _POWER_BI_TYPES[kind],
            "sourceColumn": column,
            "lineageTag": str(uuid.uuid4()),
            "summarizeBy": "none",
        }
        for column, kind in columns.items()
    ]


def _build_powerbi_partition(name: str, columns: dict[str, str]) -> dict:
    """Build one import partition for a core CSV. In: name (str), columns (dict[str,str]). Out: TMSL partition (dict)."""
    return {
        "name": name,
        "mode": "import",
        "source": {"expression": _build_m_query(name, columns), "type": "m"},
    }


def _invoice_measures() -> list[dict]:
    """Build sales overview measures on the invoices table. In: none. Out: list of TMSL measure definitions."""
    return [
        {
            "name": "Fatturato Totale",
            "expression": "SUM('invoices'[final_price])",
            "formatString": "#,##0.00",
            "lineageTag": str(uuid.uuid4()),
        },
        {
            "name": "Numero Ordini",
            "expression": "COUNTROWS('invoices')",
            "formatString": "#,##0",
            "lineageTag": str(uuid.uuid4()),
        },
        {
            "name": "Scontrino Medio",
            "expression": "DIVIDE([Fatturato Totale], [Numero Ordini], 0)",
            "formatString": "#,##0.00",
            "lineageTag": str(uuid.uuid4()),
        },
    ]


def _build_m_query(table_name: str, columns: dict[str, str]) -> list[str]:
    """Build a typed Power Query CSV import for one core table. In: table_name (str), columns (dict[str,str]). Out: M expression lines (list[str])."""
    transformations = [
        f"        {{{_m_string_literal(column)}, {_POWER_QUERY_TYPES[kind]}}}"
        for column, kind in columns.items()
    ]
    typed_columns = ",\n".join(transformations)
    return [
        "let",
        f"    Source = Csv.Document(File.Contents(ProjectCsvFolder & {_m_string_literal(table_name + '.csv')}),",
        "        [Delimiter=CsvSeparator, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),",
        "    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
        "    ChangedTypes = Table.TransformColumnTypes(PromotedHeaders, {",
        typed_columns,
        "    }, \"en-US\")",
        "in",
        "    ChangedTypes",
    ]


def _build_parameter(name: str, value: str) -> dict:
    """Build a text Power Query parameter definition. In: name (str), value (str). Out: TMSL expression definition (dict)."""
    return {
        "name": name,
        "expression": f'{value} meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        "kind": "m",
        "lineageTag": str(uuid.uuid4()),
    }


def _m_string_literal(value: str) -> str:
    """Quote a string using Power Query M escaping. In: value (str). Out: M string literal (str)."""
    return f'"{value.replace(chr(34), chr(34) * 2)}"'


def _write_sales_report(report_definition: Path, visual_dir: Path) -> None:
    """Write a one-page sales dashboard with three KPIs and two charts. In: report_definition (Path), visual_dir (Path). Out: None (writes PBIR files)."""
    _write_report_metadata(report_definition)
    _write_sales_page(report_definition)
    _write_sales_visuals(visual_dir)


def _write_report_metadata(report_definition: Path) -> None:
    """Write report-level PBIR metadata files. In: report_definition (Path). Out: None (writes report metadata)."""
    _write_report_root_metadata(report_definition)
    _write_pages_index(report_definition / "pages")


def _write_report_root_metadata(report_definition: Path) -> None:
    """Write report and version metadata files. In: report_definition (Path). Out: None (writes report metadata)."""
    _write_json(
        report_definition / "report.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.3.0/schema.json",
            "themeCollection": {
                "baseTheme": {
                    "name": "CY24SU06",
                    "reportVersionAtImport": {"visual": "2.0.0", "report": "3.3.0", "page": "2.1.0"},
                    "type": "SharedResources",
                }
            },
        },
    )
    _write_json(
        report_definition / "version.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
            "version": "2.0.0",
        },
    )


def _write_pages_index(pages_dir: Path) -> None:
    """Write the page ordering metadata. In: pages_dir (Path). Out: None (writes pages.json)."""
    pages_dir.mkdir(parents=True, exist_ok=True)
    _write_json(
        pages_dir / "pages.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
            "pageOrder": ["sales_overview"],
            "activePageName": "sales_overview",
        },
    )


def _write_sales_page(report_definition: Path) -> None:
    """Write the sales dashboard page definition. In: report_definition (Path). Out: None (writes page metadata)."""
    _write_json(
        report_definition / "pages" / "sales_overview" / "page.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
            "name": "sales_overview",
            "displayName": "Panoramica vendite",
            "displayOption": "FitToPage",
            "height": 720,
            "width": 1280,
        },
    )


def _build_sales_visuals() -> list[dict]:
    """Build the dashboard KPI and chart visuals. In: none. Out: visual definitions (list[dict])."""
    return [
        _build_visual("revenue_total", "cardVisual", "Fatturato totale", (20, 20, 390, 120), [
            ("Data", "invoices", "Fatturato Totale", "Measure"),
        ]),
        _build_visual("invoice_count", "cardVisual", "Numero ordini", (445, 20, 390, 120), [
            ("Data", "invoices", "Numero Ordini", "Measure"),
        ]),
        _build_visual("average_order", "cardVisual", "Scontrino medio", (870, 20, 390, 120), [
            ("Data", "invoices", "Scontrino Medio", "Measure"),
        ]),
        _build_visual("daily_revenue", "lineChart", "Andamento fatturato giornaliero", (20, 160, 750, 520), [
            ("Category", "invoices", "ts_date", "Column"),
            ("Y", "invoices", "Fatturato Totale", "Measure"),
        ]),
        _build_visual("sales_by_product", "clusteredBarChart", "Valore articoli venduti per prodotto", (800, 160, 460, 520), [
            ("Category", "products", "prod_name", "Column"),
            ("Y", "orders_products", "Valore articoli venduti", "Measure"),
        ]),
    ]


def _write_sales_visuals(visual_dir: Path) -> None:
    """Write visual definitions for the sales dashboard. In: visual_dir (Path). Out: None (writes visual files)."""
    for visual in _build_sales_visuals():
        _write_json(visual_dir / f"{visual['name']}" / "visual.json", visual)


def _build_visual(
    name: str,
    visual_type: str,
    title: str,
    position: tuple[int, int, int, int],
    roles: list[tuple[str, str, str, str]],
) -> dict:
    """Build a PBIR visual from projections and page coordinates. In: name, visual_type, title (str), position (x,y,width,height), roles (projection tuples). Out: visual definition (dict)."""
    x, y, width, height = position
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": 0, "height": height, "width": width, "tabOrder": y + x},
        "visual": _build_visual_content(visual_type, title, roles),
    }


def _build_visual_content(
    visual_type: str,
    title: str,
    roles: list[tuple[str, str, str, str]],
) -> dict:
    """Build the query and title properties for a visual. In: visual_type (str), title (str), roles (projection tuples). Out: visual content (dict)."""
    return {
        "visualType": visual_type,
        "query": {"queryState": _build_visual_query_state(roles)},
        "visualContainerObjects": {
            "title": [
                {
                    "properties": {
                        "show": {"expr": {"Literal": {"Value": "true"}}},
                        "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                    }
                }
            ]
        },
        "drillFilterOtherVisuals": True,
    }


def _build_visual_query_state(roles: list[tuple[str, str, str, str]]) -> dict:
    """Build visual query projections by role. In: roles (projection tuples). Out: queryState object (dict)."""
    query_state = {}
    for role, entity, prop, field_type in roles:
        query_state[role] = {"projections": [_build_visual_projection(entity, prop, field_type)]}
    return query_state


def _build_visual_projection(entity: str, prop: str, field_type: str) -> dict:
    """Build one visual field projection. In: entity (str), prop (str), field_type (str). Out: projection definition (dict)."""
    projection = {
        "field": {
            field_type: {
                "Expression": {"SourceRef": {"Entity": entity}},
                "Property": prop,
            }
        },
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }
    if field_type == "Column":
        projection["active"] = True
    return projection


def _write_json(path: Path, data: dict) -> None:
    """Write an indented UTF-8 JSON file, creating parent directories. In: path (Path), data (dict). Out: None (writes file)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
