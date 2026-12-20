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
_THEME_NAME = "KitchenSystemTheme.json"
_REPORT_VERSIONS = {"visual": "2.0.0", "report": "3.3.0", "page": "2.1.0"}
_AGGREGATIONS = {"Sum": (0, "Sum of"), "Avg": (1, "Average of")}  # PBIR aggregation Function codes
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
    _write_json(
        report_dir / "definition.pbir",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": f"../{stem}.SemanticModel"}},
        },
    )
    _write_sales_report(report_dir / "definition")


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


def _write_sales_report(report_definition: Path) -> None:
    """Write report metadata, theme, pages and visuals. In: report_definition (Path). Out: None (writes PBIR files)."""
    pages = _build_pages()
    _write_report_metadata(report_definition, [name for name, _, _ in pages])
    for name, display_name, visuals in pages:
        _write_page(report_definition, name, display_name)
        _write_visuals(report_definition / "pages" / name / "visuals", visuals)


def _write_report_metadata(report_definition: Path, page_names: list[str]) -> None:
    """Write report-level PBIR metadata and the custom theme file. In: report_definition (Path), page_names (list[str]). Out: None (writes metadata)."""
    _write_report_root_metadata(report_definition)
    _write_pages_index(report_definition / "pages", page_names)
    theme_path = report_definition.parent / "StaticResources" / "RegisteredResources" / _THEME_NAME
    _write_json(theme_path, _build_report_theme())


def _write_report_root_metadata(report_definition: Path) -> None:
    """Write report and version metadata files, registering the custom theme. In: report_definition (Path). Out: None (writes report metadata)."""
    _write_json(
        report_definition / "report.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.3.0/schema.json",
            "themeCollection": {
                "baseTheme": {"name": "CY24SU06", "reportVersionAtImport": _REPORT_VERSIONS, "type": "SharedResources"},
                "customTheme": {"name": _THEME_NAME, "reportVersionAtImport": _REPORT_VERSIONS, "type": "RegisteredResources"},
            },
            "resourcePackages": [
                {
                    "name": "RegisteredResources",
                    "type": "RegisteredResources",
                    "items": [{"name": _THEME_NAME, "path": _THEME_NAME, "type": "CustomTheme"}],
                }
            ],
        },
    )
    _write_json(
        report_definition / "version.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
            "version": "2.0.0",
        },
    )


def _write_pages_index(pages_dir: Path, page_names: list[str]) -> None:
    """Write the page ordering metadata. In: pages_dir (Path), page_names (list[str]). Out: None (writes pages.json)."""
    pages_dir.mkdir(parents=True, exist_ok=True)
    _write_json(
        pages_dir / "pages.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
            "pageOrder": page_names,
            "activePageName": page_names[0],
        },
    )


def _write_page(report_definition: Path, name: str, display_name: str) -> None:
    """Write one report page definition. In: report_definition (Path), name (str), display_name (str). Out: None (writes page.json)."""
    _write_json(
        report_definition / "pages" / name / "page.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
            "name": name,
            "displayName": display_name,
            "displayOption": "FitToPage",
            "height": 720,
            "width": 1280,
        },
    )


def _write_visuals(visual_dir: Path, visuals: list[dict]) -> None:
    """Write visual definitions of one page. In: visual_dir (Path), visuals (list[dict]). Out: None (writes visual files)."""
    for visual in visuals:
        _write_json(visual_dir / visual["name"] / "visual.json", visual)


def _build_pages() -> list[tuple[str, str, list[dict]]]:
    """Build the report pages. In: none. Out: (page name, display name, visuals) per page (list[tuple])."""
    return [
        ("sales_overview", "Panoramica vendite", _build_sales_visuals()),
        ("products", "Prodotti", _build_breakdown_visuals("products", "prod_name", "prodotto", legend=False)),
        ("categories", "Categorie", _build_breakdown_visuals("categories", "cat_name", "categoria", legend=True)),
    ]


def _build_sales_visuals() -> list[dict]:
    """Build the overview page: date filter, three invoice KPIs, revenue trend and sales by product. In: none. Out: visual definitions (list[dict])."""
    return [
        _build_visual("date_filter", "slicer", "Periodo", (20, 20, 400, 90), [
            ("Values", "invoices", "ts_date", "Column"),
        ], _slicer_objects("Between")),
        _build_visual("revenue_total", "cardVisual", "Fatturato totale", (440, 20, 260, 90), [
            ("Data", "invoices", "Fatturato Totale", "Measure"),
        ]),
        _build_visual("invoice_count", "cardVisual", "Numero ordini", (720, 20, 260, 90), [
            ("Data", "invoices", "Numero Ordini", "Measure"),
        ]),
        _build_visual("average_order", "cardVisual", "Scontrino medio", (1000, 20, 260, 90), [
            ("Data", "invoices", "Scontrino Medio", "Measure"),
        ]),
        _build_visual("daily_revenue", "lineChart", "Andamento fatturato giornaliero", (20, 130, 750, 550), [
            ("Category", "invoices", "ts_date", "Column"),
            ("Y", "invoices", "Fatturato Totale", "Measure"),
        ]),
        _build_visual("sales_by_product", "clusteredBarChart", "Valore articoli venduti per prodotto", (790, 130, 470, 550), [
            ("Category", "products", "prod_name", "Column"),
            ("Y", "orders_products", "Valore articoli venduti", "Measure"),
        ]),
    ]


def _build_breakdown_visuals(entity: str, column: str, label: str, legend: bool) -> list[dict]:
    """Build a page of quantity pie and price/quantity scatter filtered by date and by one dimension. In: entity (str), column (str), label (str, e.g. 'prodotto'), legend (bool, colour scatter by the dimension). Out: visual definitions (list[dict])."""
    scatter_roles = [
        ("Category", "invoices", "ts_date", "Column"),
        ("X", "orders_products", "qty", "Sum"),
        ("Y", "orders_products", "unit_price", "Avg"),
        ("Size", "orders_products", "Valore articoli venduti", "Measure"),
    ]
    if legend:
        scatter_roles.append(("Series", entity, column, "Column"))
    return [
        _build_visual("date_filter", "slicer", "Periodo", (20, 20, 380, 90), [
            ("Values", "invoices", "ts_date", "Column"),
        ], _slicer_objects("Between")),
        _build_visual("item_filter", "slicer", label.capitalize(), (420, 20, 300, 90), [
            ("Values", entity, column, "Column"),
        ], _slicer_objects("Dropdown")),
        _build_visual("quantity_total", "cardVisual", "Quantità venduta", (740, 20, 250, 90), [
            ("Data", "orders_products", "qty", "Sum"),
        ]),
        _build_visual("items_value", "cardVisual", "Valore articoli venduti", (1010, 20, 250, 90), [
            ("Data", "orders_products", "Valore articoli venduti", "Measure"),
        ]),
        _build_visual("quantity_share", "pieChart", f"Quantità venduta per {label}", (20, 130, 520, 550), [
            ("Category", entity, column, "Column"),
            ("Y", "orders_products", "qty", "Sum"),
        ]),
        _build_visual("price_quantity_by_date", "scatterChart", "Prezzo medio e quantità per data", (560, 130, 700, 550), scatter_roles),
    ]


def _slicer_objects(mode: str) -> dict:
    """Build slicer settings: style and hidden inner header (the container title is the label). In: mode (str, 'Between' for dates or 'Dropdown'). Out: objects (dict)."""
    return {
        "data": [{"properties": {"mode": {"expr": {"Literal": {"Value": f"'{mode}'"}}}}}],
        "header": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
    }


def _build_report_theme() -> dict:
    """Build the warm kitchen theme: palette, fonts, rounded white cards on a cream page. In: none. Out: theme file content (dict)."""
    def solid(color: str) -> dict:
        return {"solid": {"color": color}}

    return {
        "$schema": "https://powerbi.com/product/schema#reportTheme",
        "name": "KitchenSystemTheme",
        "dataColors": ["#D1495B", "#EDAE49", "#00798C", "#30638E", "#6A994E", "#8E5572", "#F28F3B", "#2E4057", "#B5838D", "#A7C957"],
        "good": "#6A994E",
        "neutral": "#EDAE49",
        "bad": "#D1495B",
        "foreground": "#3D342B",
        "background": "#FFFFFF",
        "tableAccent": "#D1495B",
        "textClasses": {
            "callout": {"fontSize": 28, "fontFace": "Segoe UI Semibold", "color": "#D1495B"},
            "title": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": "#3D342B"},
            "header": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": "#3D342B"},
            "label": {"fontSize": 10, "fontFace": "Segoe UI", "color": "#5B5047"},
        },
        "visualStyles": {
            "page": {"*": {"background": [{"color": solid("#FBF7F2"), "transparency": 0}]}},
            "*": {
                "*": {
                    "title": [{"show": True, "alignment": "left", "fontFamily": "Segoe UI Semibold", "fontSize": 12, "fontColor": solid("#5B5047")}],
                    "background": [{"show": True, "color": solid("#FFFFFF"), "transparency": 0}],
                    "border": [{"show": True, "color": solid("#EADFD3"), "radius": 10, "width": 1}],
                }
            },
        },
    }


def _build_visual(
    name: str,
    visual_type: str,
    title: str,
    position: tuple[int, int, int, int],
    roles: list[tuple[str, str, str, str]],
    objects: dict | None = None,
) -> dict:
    """Build a PBIR visual from projections and page coordinates. In: name, visual_type, title (str), position (x,y,width,height), roles (role, entity, property, kind tuples), objects (dict|None, visual settings). Out: visual definition (dict)."""
    x, y, width, height = position
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": 0, "height": height, "width": width, "tabOrder": y + x},
        "visual": _build_visual_content(visual_type, title, roles, objects),
    }


def _build_visual_content(
    visual_type: str,
    title: str,
    roles: list[tuple[str, str, str, str]],
    objects: dict | None = None,
) -> dict:
    """Build the query, settings and title properties for a visual. In: visual_type (str), title (str), roles (projection tuples), objects (dict|None). Out: visual content (dict)."""
    content = {
        "visualType": visual_type,
        "query": {"queryState": _build_visual_query_state(roles)},
        "visualContainerObjects": {
            "title": [
                {
                    "properties": {
                        "show": {"expr": {"Literal": {"Value": "true"}}},
                        "text": {"expr": {"Literal": {"Value": "'" + title.replace("'", "''") + "'"}}},
                    }
                }
            ]
        },
        "drillFilterOtherVisuals": True,
    }
    if objects:
        content["objects"] = objects
    return content


def _build_visual_query_state(roles: list[tuple[str, str, str, str]]) -> dict:
    """Build visual query projections by role. In: roles (projection tuples). Out: queryState object (dict)."""
    query_state = {}
    for role, entity, prop, field_type in roles:
        query_state[role] = {"projections": [_build_visual_projection(entity, prop, field_type)]}
    return query_state


def _build_visual_projection(entity: str, prop: str, field_type: str) -> dict:
    """Build one visual field projection. In: entity (str), prop (str), field_type (str: Column, Measure, or an aggregation in _AGGREGATIONS applied to a column). Out: projection definition (dict)."""
    reference = {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}
    if field_type in _AGGREGATIONS:
        function, label = _AGGREGATIONS[field_type]
        return {
            "field": {"Aggregation": {"Expression": {"Column": reference}, "Function": function}},
            "queryRef": f"{field_type}({entity}.{prop})",
            "nativeQueryRef": f"{label} {prop}",
        }
    projection = {
        "field": {field_type: reference},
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
