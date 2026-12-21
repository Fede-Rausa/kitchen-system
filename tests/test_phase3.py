"""Automated tests for Phase 3 (M6a printing, M6b template editor, M7 notebook/calculator, M8a Excel export)."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import customtkinter as ctk
import polars as pl
from ks.datacenter.app_config import default_app_config, save_app_config
from ks.datacenter.exporter import (
    export_tables_to_excel,
    list_exportable_tables,
    sanitize_excel_sheet_name,
)
from ks.datacenter.ks_datacenter import Datacenter
from ks.datacenter.ks_general_settings import ProjectSettings
from ks.datacenter.powerbi_exporter import export_powerbi_sales_report
from ks.datacenter.schema import CORE_SCHEMA, TABLE_ORDER
from ks.datacenter.notebook_logic import (
    MAX_EXPR_LENGTH,
    safe_evaluate_arithmetic,
    safe_resolve_note_path,
    validate_note_filename,
)
from ks.datacenter.printer_engine import (
    SUPPORTED_BOX_TYPES,
    load_template,
    print_order_documents,
    render_template_commands,
    safe_resolve_template_path,
    save_template,
)
from ks.datacenter.project_manager import create_project
from ks.i18n.translator import t
from ks_main import App


class TestM6PrinterEngine(unittest.TestCase):
    """Tests for M6a receipt/voucher printing engine, copies, error handling and security."""

    def test_all_14_box_types_render(self):
        """Verify all 14 documented boxTypes render cleanly into draw commands. In: none. Out: None."""
        tpl = {f"b{i}": {"boxType": bt, "text": "Hello"} for i, bt in enumerate(SUPPORTED_BOX_TYPES)}
        ctx = {
            "invoice_id": 7,
            "currency": "€",
            "timestamp": "2026-12-11 19:00:00",
            "customer_name": "Mario",
            "table_id": "01",
            "payment_method": "Contanti",
            "base_price": 10.0,
            "total_discounts": 1.5,
            "final_price": 8.5,
            "notes": "No cipolla",
            "products": [{"name": "Margherita", "qty": 1, "unit_price": 7.5}],
            "menus": [{"name": "Menu Combo", "qty": 1, "unit_discount": 1.5}],
            "vouchers": [{"name": "Buono 5", "qty": 1, "amount": 5.0}],
        }
        cmds = render_template_commands(tpl, ctx)
        self.assertEqual(len(cmds), len(SUPPORTED_BOX_TYPES))

    def test_copies_purchased_vouchers_and_skip_when_no_printer(self):
        """Verify receipt_copies and purchased_vouchers count, and clean skip with no printer. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            proj = create_project(Path(tmp), "PrintDemo", demo=True)
            ctx = {"invoice_id": 1, "currency": "€", "products": [], "menus": [], "vouchers": []}

            skipped = print_order_documents(proj, None, 3, ctx, [{"name": "B5", "qty": 2, "unit_price": 5.0}])
            self.assertTrue(skipped["skipped"])
            self.assertEqual(skipped["printed_receipts"], 0)

            calls = []

            def fake_printer(printer_name, commands, doc_name):
                calls.append((printer_name, doc_name))

            res = print_order_documents(
                proj,
                "Microsoft Print to PDF",
                receipt_copies=2,
                order_ctx=ctx,
                purchased_vouchers=[{"name": "B5", "qty": 3, "unit_price": 5.0, "printer_template": "default_voucher.json"}],
                printer_fn=fake_printer,
            )
            self.assertEqual(res["printed_receipts"], 2)
            self.assertEqual(res["printed_vouchers"], 3)
            self.assertEqual(res["errors"], [])
            self.assertEqual(len(calls), 5)

    def test_template_validation_unreadable_and_path_traversal(self):
        """Verify template path traversal is blocked and unreadable JSON raises ValueError. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            p = safe_resolve_template_path(folder, "my_tpl")
            self.assertEqual(p.name, "my_tpl.json")
            # Path traversal strips directory or blocks escape
            p2 = safe_resolve_template_path(folder, "../../evil.json")
            self.assertEqual(p2.parent, folder.resolve())

            bad = folder / "corrupt.json"
            bad.write_text("{bad json", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_template(bad)

            valid_path = folder / "ok.json"
            save_template(valid_path, {"b1": {"boxType": "textBox", "text": "Hi"}}, overwrite=False)
            with self.assertRaises(FileExistsError):
                save_template(valid_path, {"b1": {"boxType": "textBox", "text": "Hi"}}, overwrite=False)

            # S1b: failed os.replace leaves existing template intact and removes temp file
            before_text = valid_path.read_text(encoding="utf-8")
            with patch("ks.datacenter.ks_general_settings.os.replace", side_effect=OSError("replace failed")):
                with self.assertRaises(OSError):
                    save_template(valid_path, {"b1": {"boxType": "textBox", "text": "Changed"}}, overwrite=True)
            self.assertEqual(valid_path.read_text(encoding="utf-8"), before_text)
            self.assertEqual(list(folder.glob("*.tmp")), [])

    def test_print_failure_does_not_lose_saved_invoice_and_reprint_does_not_duplicate(self):
        """Verify Cassa saves order BEFORE printing, keeps it on print error, and reprint does not add rows. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg = default_app_config(tmp_path)
            save_app_config(cfg, tmp_path / "app_config.json")
            proj_dir = create_project(tmp_path / "projects", "Demo_Print", demo=True)

            app = App()
            app.withdraw()
            try:
                app.app_config = cfg
                app.open_project(proj_dir, initial_screen="cassa")
                app.project_settings.update({"printer_name": "FakePrinter", "receipt_copies": 2})
                cassa = app.screens["cassa"]
                initial_count = len(app.dc.database["invoices"])

                # Simulate print failure during new order confirm
                cassa.prod_spinboxes[1].add(1)
                with patch("ks.ui.ks_cassa.print_order_documents", return_value={"errors": ["Printer offline"]}) as mock_print, \
                     patch("ks.ui.ks_cassa.CTkMessagebox") as mock_msg:
                    cassa.on_confirm_click()
                    self.assertEqual(mock_print.call_count, 1)
                    self.assertTrue(mock_msg.called)

                # Order MUST be saved even though printing failed
                self.assertEqual(len(app.dc.database["invoices"]), initial_count + 1)

                # Load saved order and reprint -> does NOT add an invoice and passes purchased_vouchers=[]
                saved_id = max(r["invoice_id"] for r in app.dc.get_table_dicts("invoices"))
                cassa.on_mode_change("Modifica ordine")
                cassa.invoice_search.set(str(saved_id).zfill(3))
                cassa.on_load_invoice_click()
                with patch("ks.ui.ks_cassa.print_order_documents", return_value={"errors": []}) as mock_reprint:
                    cassa.on_reprint_click()
                    self.assertEqual(mock_reprint.call_count, 1)
                    self.assertEqual(mock_reprint.call_args.kwargs["purchased_vouchers"], [])
                self.assertEqual(len(app.dc.database["invoices"]), initial_count + 1)
            finally:
                app.destroy()

    def test_menu_16_and_1250_two_copies_one_voucher_plus_printer_960x620(self):
        """Verify 16.00 menu order, 12.50 order with 2 receipt copies + 1 voucher, and PrinterEditor layout at 960x620. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg = default_app_config(tmp_path)
            save_app_config(cfg, tmp_path / "app_config.json")
            proj_dir = create_project(tmp_path / "projects", "Demo_Verify", demo=True)

            app = App()
            app.withdraw()
            try:
                app.geometry("960x620")
                app.app_config = cfg
                app.open_project(proj_dir, initial_screen="cassa")
                app.project_settings.update({"printer_name": "Microsoft Print to PDF", "receipt_copies": 2})
                cassa = app.screens["cassa"]

                # Order 1: 2 Margherite + 1 Coca Cola -> 17.50 - 1.50 = 16.00
                cassa.prod_spinboxes[1].set(2)
                cassa.prod_spinboxes[6].set(1)
                cassa.on_product_qty_changed()
                self.assertEqual(cassa.total_var.get(), "€ 16.00")
                with patch("ks.ui.ks_cassa.print_order_documents", return_value={"errors": []}):
                    cassa.on_confirm_click()

                # Order 2: 12.50 (2 Margherite + 1 Coca Cola - 1.50 menu - 5.00 use voucher + 1 buy voucher? -> 2x7.50=15 + 5.00 buy = 20 - 1.50 - 5.00 - 1.00 = 12.50, or 1 Margherita 7.50 + 1 buy voucher 5.00 = 12.50)
                cassa.prod_spinboxes[1].set(1)
                cassa.v_sold_spinboxes[1].set(1)
                cassa.on_menu_or_voucher_changed()
                self.assertEqual(cassa.total_var.get(), "€ 12.50")

                printed_docs = []

                def fake_sender(printer_name, commands, doc_name):
                    printed_docs.append((printer_name, doc_name))

                with patch("ks.datacenter.printer_engine._send_commands_windows", side_effect=fake_sender), \
                     patch("ks.datacenter.printer_engine.is_printing_available", return_value=True):
                    cassa.on_confirm_click()

                # 2 receipt copies + 1 purchased voucher = 3 print jobs
                self.assertEqual(len(printed_docs), 3)
                self.assertEqual(sum(1 for _, d in printed_docs if "Receipt" in d), 2)
                self.assertEqual(sum(1 for _, d in printed_docs if "Voucher" in d), 1)

                # PrinterEditor at 960x620: all block cards fit cleanly
                app.show_screen("printer")
                app.update()
                printer = app.screens["printer"]
                self.assertGreater(len(printer.block_widgets), 0)
                for rec in printer.block_widgets:
                    self.assertLessEqual(rec["card"].winfo_reqwidth(), 960)
                    self.assertEqual(rec["type"].cget("state"), "readonly")
                    labels = [w.cget("text") for w in rec["card"].winfo_children() if isinstance(w, ctk.CTkLabel)]
                    self.assertIn(t("printer.block.type"), labels)
                    self.assertIn(t("printer.block.text"), labels)
            finally:
                app.destroy()

    def test_selected_receipt_template_persists_and_falls_back_cleanly(self):
        """Verify receipt_template setting defaults, persists across reopen, is used on new orders, and falls back with warning if missing/corrupt. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg = default_app_config(tmp_path)
            save_app_config(cfg, tmp_path / "app_config.json")
            proj_dir = create_project(tmp_path / "projects", "Demo_Tpl", demo=True)

            # Create a custom receipt template with a distinct header text
            custom_tpl = {
                "b1": {
                    "boxType": "textBox",
                    "fontfamily": "Arial",
                    "fontsize": 24,
                    "fontweight": 700,
                    "leftspace": 40,
                    "topspace": 20,
                    "linespace": 24,
                    "text": "CUSTOM RECEIPT HEADER",
                }
            }
            custom_path = proj_dir / "json" / "receipts_templates" / "custom_receipt.json"
            save_template(custom_path, custom_tpl, overwrite=True)

            # Default on existing project is default_receipt.json
            ps = ProjectSettings(proj_dir)
            self.assertEqual(ps.get("receipt_template"), "default_receipt.json")

            # Select custom_receipt.json in GeneralSettingsScreen and save
            app = App()
            app.withdraw()
            try:
                app.app_config = cfg
                app.open_project(proj_dir, initial_screen="settings")
                settings_screen = app.screens["settings"]
                self.assertIn("custom_receipt.json", settings_screen.receipt_tpl_combo.cget("values"))
                settings_screen.receipt_tpl_combo.set("custom_receipt.json")
                settings_screen.printer_combo.set("Microsoft Print to PDF")
                settings_screen.on_save_click()
            finally:
                app.destroy()

            # Reopen project -> choice persisted
            app2 = App()
            app2.withdraw()
            try:
                app2.app_config = cfg
                app2.open_project(proj_dir, initial_screen="cassa")
                self.assertEqual(app2.project_settings.get("receipt_template"), "custom_receipt.json")
                cassa = app2.screens["cassa"]

                captured_cmds = []

                def fake_sender(printer_name, commands, doc_name):
                    captured_cmds.append(commands)

                cassa.prod_spinboxes[1].set(1)
                with patch("ks.datacenter.printer_engine._send_commands_windows", side_effect=fake_sender), \
                     patch("ks.datacenter.printer_engine.is_printing_available", return_value=True):
                    cassa.on_confirm_click()

                self.assertEqual(len(captured_cmds), 1)
                self.assertEqual(captured_cmds[0][0]["lines"], ["CUSTOM RECEIPT HEADER"])

                # Corrupt/delete selected template -> warns and falls back to default_receipt.json without losing order
                custom_path.unlink()
                cassa.prod_spinboxes[1].set(1)
                before_count = len(app2.dc.database["invoices"])
                with patch("ks.datacenter.printer_engine._send_commands_windows", side_effect=fake_sender), \
                     patch("ks.datacenter.printer_engine.is_printing_available", return_value=True), \
                     patch("ks.ui.ks_cassa.CTkMessagebox") as mock_msg:
                    cassa.on_confirm_click()
                    self.assertTrue(mock_msg.called)

                self.assertEqual(len(app2.dc.database["invoices"]), before_count + 1)
                self.assertEqual(len(captured_cmds), 2)
                self.assertIn("KITCHEN SYSTEM", captured_cmds[1][0]["lines"][0])
            finally:
                app2.destroy()


class TestM7NotebookAndCalculator(unittest.TestCase):
    """Tests for M7 safe AST calculator, note filename validation and NotebookScreen."""

    def test_safe_calculator_and_limits(self):
        """Verify arithmetic operators work, eval/code injection is rejected, and length/exponent limits hold. In: none. Out: None."""
        self.assertEqual(safe_evaluate_arithmetic("((10000)**(1/2) + 7*5 - 1)/2"), 67)
        self.assertEqual(safe_evaluate_arithmetic("2^3 + 10 % 3"), 9)
        with self.assertRaises(ValueError):
            safe_evaluate_arithmetic("__import__('os').system('echo hi')")
        with self.assertRaises(ValueError):
            safe_evaluate_arithmetic("1" * (MAX_EXPR_LENGTH + 1))
        with self.assertRaises(ValueError):
            safe_evaluate_arithmetic("2 ** 5000")

    def test_note_filename_validation(self):
        """Verify .txt and .md accepted and traversal blocked. In: none. Out: None."""
        self.assertEqual(validate_note_filename("appunti"), "appunti.txt")
        self.assertEqual(validate_note_filename("menu.md"), "menu.md")
        with self.assertRaises(ValueError):
            validate_note_filename("bad.exe")
        with tempfile.TemporaryDirectory() as tmp:
            p = safe_resolve_note_path(Path(tmp), "../secret.md")
            self.assertEqual(p.parent, Path(tmp).resolve())


class TestM8aExcelExport(unittest.TestCase):
    """Tests for M8a Excel and M8b Power BI exports."""

    def test_sheet_name_sanitization_and_uniqueness(self):
        """Verify Excel sheet names respect <=31 chars, strip invalid chars and stay distinct. In: none. Out: None."""
        used: set[str] = set()
        s1 = sanitize_excel_sheet_name("a_very_long_table_name_that_exceeds_31_chars", used)
        s2 = sanitize_excel_sheet_name("a_very_long_table_name_that_exceeds_31_chars_2", used)
        self.assertLessEqual(len(s1), 31)
        self.assertLessEqual(len(s2), 31)
        self.assertNotEqual(s1, s2)
        s3 = sanitize_excel_sheet_name("bad[name]:*?/\\", used)
        self.assertFalse(any(ch in s3 for ch in "[]:*?/\\"))

    def test_export_core_and_derived_tables_preserves_csvs(self):
        """Verify exporting core + derived tables creates valid .xlsx sheets without touching CSVs. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = create_project(root, "ExcelDemo", demo=True)
            # Add a derived table
            derived_df = pl.DataFrame({"prod_name": ["Margherita"], "tot_qty": [5]})
            derived_df.write_csv(proj / "csv_derived" / "top_products.csv", separator=";")

            dc = Datacenter(proj)
            inv_csv_before = (proj / "csv" / "invoices.csv").read_bytes()
            groups = list_exportable_tables(dc)
            self.assertIn("top_products", groups["derived"])

            out_xlsx = root / "export_test.xlsx"
            res = export_tables_to_excel(dc, ["invoices", "products", "top_products"], out_xlsx)
            self.assertEqual(res["tables_exported"], 3)
            self.assertTrue(out_xlsx.exists())
            self.assertEqual((proj / "csv" / "invoices.csv").read_bytes(), inv_csv_before)

            # Verify workbook contains 3 worksheets and expected cell text
            with zipfile.ZipFile(out_xlsx, "r") as zf:
                names = zf.namelist()
                self.assertIn("xl/worksheets/sheet1.xml", names)
                self.assertIn("xl/worksheets/sheet2.xml", names)
                self.assertIn("xl/worksheets/sheet3.xml", names)
                wb_xml = zf.read("xl/workbook.xml").decode("utf-8")
                self.assertIn("invoices", wb_xml)
                self.assertIn("products", wb_xml)
                self.assertIn("top_products", wb_xml)

    def test_powerbi_sales_report_contains_model_visuals_and_project_paths(self):
        """Verify the PBIP export contains schema relationships, the selected dashboard visuals, and project CSV paths. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project(Path(tmp), "PowerBIDemo", demo=True)
            pbip_path = export_powerbi_sales_report(project, csv_separator=";")
            package = pbip_path.parent
            stem = pbip_path.stem
            model_path = package / f"{stem}.SemanticModel" / "model.bim"
            report_definition = package / f"{stem}.Report" / "definition"

            pbip = json.loads(pbip_path.read_text(encoding="utf-8"))
            model = json.loads(model_path.read_text(encoding="utf-8"))["model"]
            expressions = {entry["name"]: entry["expression"] for entry in model["expressions"]}
            tables = {table["name"]: table for table in model["tables"]}
            expected_relationships = sum(len(spec["fks"]) for spec in CORE_SCHEMA.values())
            relationships = {item["name"]: item for item in model["relationships"]}
            visual_files = list((report_definition / "pages" / "sales_overview" / "visuals").glob("*/visual.json"))
            visual_types = {
                json.loads(path.read_text(encoding="utf-8"))["visual"]["visualType"]
                for path in visual_files
            }

            self.assertEqual(pbip["artifacts"][0]["report"]["path"], f"{stem}.Report")
            self.assertEqual(set(tables), set(TABLE_ORDER))
            self.assertEqual(len(model["relationships"]), expected_relationships)
            self.assertFalse(relationships["rel_voucher_types_prod_id"]["isActive"])
            self.assertNotIn("isActive", relationships["rel_voucher_types_category_id"])
            self.assertIn(str((project / "csv").resolve()), expressions["ProjectCsvFolder"])
            self.assertEqual(expressions["CsvSeparator"], '";" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]')
            self.assertEqual(
                visual_types,
                {"textbox", "slicer", "cardVisual", "lineStackedColumnComboChart", "donutChart", "clusteredBarChart"},
            )
            self.assertEqual(len(visual_files), 8)
            self.assertEqual(len(tables["invoices"]["measures"]), 3)

    def test_powerbi_report_pages_use_existing_model_fields_and_do_not_overlap(self):
        """Verify every page visual references real model columns/measures, fits the canvas without overlaps, and the theme is registered on disk. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project(Path(tmp), "PowerBIPages", demo=True)
            pbip_path = export_powerbi_sales_report(project)
            package, stem = pbip_path.parent, pbip_path.stem
            report_dir = package / f"{stem}.Report"
            model = json.loads((package / f"{stem}.SemanticModel" / "model.bim").read_text(encoding="utf-8"))["model"]
            fields = {
                table["name"]: {
                    "Column": {column["name"] for column in table["columns"]},
                    "Measure": {measure["name"] for measure in table.get("measures", [])},
                }
                for table in model["tables"]
            }
            pages = json.loads((report_dir / "definition" / "pages" / "pages.json").read_text(encoding="utf-8"))
            self.assertEqual(pages["pageOrder"], ["sales_overview", "products", "categories"])

            for page_name in pages["pageOrder"]:
                visuals = [
                    json.loads(path.read_text(encoding="utf-8"))
                    for path in (report_dir / "definition" / "pages" / page_name / "visuals").glob("*/visual.json")
                ]
                self.assertGreaterEqual(len(visuals), 6)
                self.assertEqual(sum(v["visual"]["visualType"] == "textbox" for v in visuals), 1, f"one header on {page_name}")
                for visual in visuals:
                    query = visual["visual"].get("query", {})
                    used = [p["field"] for role in query.get("queryState", {}).values() for p in role["projections"]]
                    used += [item["field"] for item in query.get("sortDefinition", {}).get("sort", [])]
                    for field in used:
                        if "Aggregation" in field:
                            field = field["Aggregation"]["Expression"]
                        kind, reference = next(iter(field.items()))
                        entity = reference["Expression"]["SourceRef"]["Entity"]
                        self.assertIn(reference["Property"], fields[entity][kind], f"{page_name}: {entity}.{reference['Property']}")
                    if visual["visual"]["visualType"] == "cardVisual":
                        self.assertGreaterEqual(visual["position"]["height"], 140, "cards below 140 px clip their content")
                        self.assertGreaterEqual(visual["position"]["width"], 290)
                        label = visual["visual"]["objects"]["label"][0]["properties"]["show"]["expr"]["Literal"]["Value"]
                        self.assertEqual(label, "false", "KPI title would be shown twice")
                    if page_name != "sales_overview" and visual["name"] == "item_filter":
                        selection = visual["visual"]["objects"]["selection"][0]["properties"]
                        self.assertEqual(selection["singleSelect"]["expr"]["Literal"]["Value"], "false")
                    if visual["visual"]["visualType"] == "pivotTable":
                        self.assertEqual(len(visual["visual"]["query"]["queryState"]["Values"]["projections"]), 2)
                boxes = [visual["position"] for visual in visuals]
                for box in boxes:
                    self.assertLessEqual(box["x"] + box["width"], 1280)
                    self.assertLessEqual(box["y"] + box["height"], 720)
                for index, first in enumerate(boxes):
                    for second in boxes[index + 1:]:
                        separated = (
                            first["x"] + first["width"] <= second["x"] or second["x"] + second["width"] <= first["x"]
                            or first["y"] + first["height"] <= second["y"] or second["y"] + second["height"] <= first["y"]
                        )
                        self.assertTrue(separated, f"overlapping visuals on {page_name}")

            report = json.loads((report_dir / "definition" / "report.json").read_text(encoding="utf-8"))
            theme_item = report["resourcePackages"][0]["items"][0]
            self.assertEqual(report["themeCollection"]["customTheme"]["name"], theme_item["name"])
            self.assertTrue((report_dir / "StaticResources" / "RegisteredResources" / theme_item["path"]).is_file())

    def test_powerbi_export_never_overwrites_existing_report(self):
        """Verify repeated PBIP exports use a new package name and preserve the first report. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project(Path(tmp), "PowerBINoOverwrite", demo=True)
            first = export_powerbi_sales_report(project)
            first_bytes = first.read_bytes()
            second = export_powerbi_sales_report(project)

            self.assertNotEqual(first.parent, second.parent)
            self.assertEqual(first.read_bytes(), first_bytes)
            self.assertTrue(second.is_file())


if __name__ == "__main__":
    unittest.main()
