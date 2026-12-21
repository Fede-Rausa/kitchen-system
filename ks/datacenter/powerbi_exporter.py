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
    """Build the report pages, each starting with a minimal header. In: none. Out: (page name, display name, visuals) per page (list[tuple])."""
    pages = [
        ("sales_overview", "Panoramica vendite", _build_sales_visuals()),
        ("products", "Prodotti", _build_breakdown_visuals("products", "prod_name", "prodotto")),
        ("categories", "Categorie", _build_breakdown_visuals("categories", "cat_name", "categoria")),
    ]
    return [(name, display_name, [_build_header(display_name)] + visuals) for name, display_name, visuals in pages]


def _build_header(page_title: str) -> dict:
    """Build the minimal page header: app name and page title, no box. In: page_title (str). Out: textbox visual definition (dict)."""
    semibold = "'Segoe UI Semibold', wf_segoe-ui_semibold, helvetica, arial, sans-serif"
    regular = "'Segoe UI', wf_segoe-ui_normal, helvetica, arial, sans-serif"
    runs = [
        {"value": "Kitchen System", "textStyle": {"fontFamily": semibold, "fontSize": "16pt", "color": "#3D342B"}},
        {"value": f"   ·   {page_title}", "textStyle": {"fontFamily": regular, "fontSize": "12pt", "color": "#8A7F74"}},
    ]
    hidden = {"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}
    visual = {
        "visualType": "textbox",
        "objects": {"general": [{"properties": {"paragraphs": [{"textRuns": runs}]}}]},
        "visualContainerObjects": {"title": [hidden], "background": [hidden], "border": [hidden]},
        "drillFilterOtherVisuals": True,
    }
    return _build_container("header", (20, 12, 1240, 44), visual)


def _build_card(name: str, title: str, x: int, entity: str, prop: str, kind: str) -> dict:
    """Build a KPI card in the top row (290x140, the minimum that avoids clipping). In: name, title (str), x (int), entity, prop, kind (field reference). Out: visual definition (dict)."""
    # the container title names the KPI, so the label inside the card is hidden (showing both repeats it and clips)
    hidden_label = {"label": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}, "selector": {"id": "default"}}]}
    return _build_visual(name, "cardVisual", title, (x, 64, 290, 140), [("Data", entity, prop, kind)], hidden_label)


def _build_sales_visuals() -> list[dict]:
    """Build the overview page: date filter, three invoice KPIs, orders and revenue per day, payment method split. In: none. Out: visual definitions (list[dict])."""
    return [
        _build_visual("date_filter", "slicer", "Periodo", (20, 64, 322, 140), [
            ("Values", "invoices", "ts_date", "Column"),
        ], _slicer_objects("Between")),
        _build_card("revenue_total", "Fatturato totale", 358, "invoices", "Fatturato Totale", "Measure"),
        _build_card("invoice_count", "Numero ordini", 664, "invoices", "Numero Ordini", "Measure"),
        _build_card("average_order", "Scontrino medio", 970, "invoices", "Scontrino Medio", "Measure"),
        _build_visual("daily_orders_revenue", "lineStackedColumnComboChart", "Ordini (colonne) e fatturato (linea) per giorno", (20, 220, 800, 480), [
            ("Category", "invoices", "ts_date", "Column"),
            ("Y", "invoices", "Numero Ordini", "Measure"),
            ("Y2", "invoices", "Fatturato Totale", "Measure"),
        ]),
        _build_visual("revenue_by_payment", "donutChart", "Fatturato per metodo di pagamento", (836, 220, 424, 232), [
            ("Category", "invoices", "payment_method", "Column"),
            ("Y", "invoices", "Fatturato Totale", "Measure"),
        ]),
        _build_visual("average_order_by_payment", "clusteredBarChart", "Scontrino medio per metodo di pagamento", (836, 468, 424, 232), [
            ("Category", "invoices", "payment_method", "Column"),
            ("Y", "invoices", "Scontrino Medio", "Measure"),
        ]),
    ]


def _build_breakdown_visuals(entity: str, column: str, label: str) -> list[dict]:
    """Build a page filtered by date and by several products/categories: KPIs, quantity pie, pivot table, value per date stacked by item. In: entity (str), column (str), label (str, e.g. 'prodotto'). Out: visual definitions (list[dict])."""
    qty = ("orders_products", "qty", "Sum")
    value = ("orders_products", "Valore articoli venduti", "Measure")
    return [
        _build_visual("date_filter", "slicer", "Periodo", (20, 64, 306, 140), [
            ("Values", "invoices", "ts_date", "Column"),
        ], _slicer_objects("Between")),
        _build_visual("item_filter", "slicer", label.capitalize(), (342, 64, 306, 140), [
            ("Values", entity, column, "Column"),
        ], _slicer_objects("Dropdown")),
        _build_card("quantity_total", "Quantità venduta", 664, *qty),
        _build_card("items_value", "Valore articoli venduti", 970, *value),
        _build_visual("quantity_share", "pieChart", f"Quantità venduta per {label}", (20, 220, 400, 210), [
            ("Category", entity, column, "Column"),
            ("Y", *qty),
        ], sort=qty),
        _build_visual("detail_pivot", "pivotTable", f"Dettaglio per {label}", (20, 446, 400, 254), [
            ("Rows", entity, column, "Column"),
            ("Values", *qty, "Quantità"),
            ("Values", *value, "Valore"),
        ], _pivot_objects(), sort=value),
        _build_visual("value_by_date", "columnChart", f"Valore venduto per data e {label}", (436, 220, 824, 480), [
            ("Category", "invoices", "ts_date", "Column"),
            ("Series", entity, column, "Column"),
            ("Y", *value),
        ]),
    ]


def _slicer_objects(mode: str) -> dict:
    """Build slicer settings: style, hidden inner header (the container title is the label) and, for dropdowns, multi-selection. In: mode (str, 'Between' for dates or 'Dropdown'). Out: objects (dict)."""
    def literal(value: str) -> dict:
        return {"expr": {"Literal": {"Value": value}}}

    objects = {
        "data": [{"properties": {"mode": literal(f"'{mode}'")}}],
        "header": [{"properties": {"show": literal("false")}}],
    }
    if mode == "Dropdown":
        objects["selection"] = [{"properties": {"singleSelect": literal("false"), "strictSingleSelect": literal("false")}}]
    return objects


def _pivot_objects() -> dict:
    """Build pivot table settings: columns share the width instead of overflowing next to other visuals. In: none. Out: objects (dict)."""
    return {"columnHeaders": [{"properties": {"autoSizeColumnWidth": {"expr": {"Literal": {"Value": "false"}}}}}]}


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


def _build_container(name: str, position: tuple[int, int, int, int], visual: dict) -> dict:
    """Wrap a visual with its name and page coordinates. In: name (str), position (x, y, width, height), visual (dict). Out: PBIR visual container (dict)."""
    x, y, width, height = position
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": 0, "height": height, "width": width, "tabOrder": y + x},
        "visual": visual,
    }


def _build_visual(
    name: str,
    visual_type: str,
    title: str,
    position: tuple[int, int, int, int],
    roles: list[tuple[str, ...]],
    objects: dict | None = None,
    sort: tuple[str, str, str] | None = None,
) -> dict:
    """Build a PBIR visual from projections and page coordinates. In: name, visual_type, title (str), position (x,y,width,height), roles ((role, entity, property, kind[, display name]) tuples), objects (dict|None, visual settings), sort ((entity, property, kind)|None, descending). Out: visual definition (dict)."""
    return _build_container(name, position, _build_visual_content(visual_type, title, roles, objects, sort))


def _build_visual_content(
    visual_type: str,
    title: str,
    roles: list[tuple[str, ...]],
    objects: dict | None = None,
    sort: tuple[str, str, str] | None = None,
) -> dict:
    """Build the query, settings and title properties for a visual. In: visual_type (str), title (str), roles (projection tuples), objects (dict|None), sort ((entity, property, kind)|None). Out: visual content (dict)."""
    query = {"queryState": _build_visual_query_state(roles)}
    if sort:
        query["sortDefinition"] = {"sort": [{"field": _build_visual_projection(*sort)["field"], "direction": "Descending"}]}
    content = {
        "visualType": visual_type,
        "query": query,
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


def _build_visual_query_state(roles: list[tuple[str, ...]]) -> dict:
    """Build visual query projections by role (a role can hold several fields). In: roles ((role, entity, property, kind[, display name]) tuples). Out: queryState object (dict)."""
    query_state = {}
    for role, entity, prop, field_type, *display_name in roles:
        projection = _build_visual_projection(entity, prop, field_type)
        if display_name:
            projection["displayName"] = display_name[0]
        query_state.setdefault(role, {"projections": []})["projections"].append(projection)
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
