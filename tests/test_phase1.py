"""Automated no-GUI tests for Phase 1 modules, schema.json sync, UOM conversions, payment_method enum and demo data."""

from datetime import date, time
import json
from pathlib import Path
import tempfile
import unittest
from ks.datacenter.app_config import load_app_config, save_app_config
from ks.datacenter.dbml_to_schema import DEFAULT_DBML_PATH, DEFAULT_SCHEMA_JSON_PATH, parse_dbml
from ks.datacenter.ks_schema_dbml import KS_SCHEMA_DBML
from ks.datacenter.ks_datacenter import Datacenter
from ks.datacenter.ks_general_settings import ProjectSettings, list_available_printers
from ks.datacenter.project_manager import (
    create_project,
    delete_project,
    list_projects,
    merge_projects,
)
from ks.datacenter.schema import CORE_SCHEMA, PAYMENT_METHODS, TABLE_ORDER
from ks.datacenter.uom import convert_uom
from ks.i18n.translations import EN_TRANSLATIONS, IT_TRANSLATIONS
from ks.i18n.translator import get_language, load_language, t


class TestI18nAndAppConfig(unittest.TestCase):
    """Tests for IT/EN translations and global app_config.json."""

    def test_it_and_en_have_identical_keys(self):
        """Verify JSON files and embedded dicts agree and define the same translation keys. In: none. Out: None."""
        i18n_dir = Path("ks/i18n")
        it_data = json.loads((i18n_dir / "it.json").read_text(encoding="utf-8"))
        en_data = json.loads((i18n_dir / "en.json").read_text(encoding="utf-8"))
        self.assertEqual(it_data, IT_TRANSLATIONS)
        self.assertEqual(en_data, EN_TRANSLATIONS)
        self.assertEqual(set(it_data.keys()), set(en_data.keys()))
        for method in PAYMENT_METHODS:
            self.assertIn(f"payment.{method}", it_data)

    def test_load_language_and_format(self):
        """Verify language switching and placeholder formatting. In: none. Out: None."""
        load_language("en")
        self.assertEqual(get_language(), "en")
        self.assertEqual(t("nav.cassa"), "Register")
        self.assertEqual(t("payment.cash"), "Cash")
        load_language("it")
        self.assertEqual(t("nav.cassa"), "Cassa")
        self.assertEqual(t("payment.cash"), "Contanti")

    def test_app_config_roundtrip(self):
        """Verify global app_config.json creation, update and reload. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "app_config.json"
            cfg = load_app_config(cfg_path)
            self.assertEqual(cfg["language"], "it")
            cfg["language"] = "en"
            cfg["last_opened_project"] = "MyBar"
            save_app_config(cfg, cfg_path)
            reloaded = load_app_config(cfg_path)
            self.assertEqual(reloaded["language"], "en")
            self.assertEqual(reloaded["last_opened_project"], "MyBar")


class TestSchemaSyncAndUom(unittest.TestCase):
    """Tests for DBML -> docs/schema.json sync and UOM conversion factors."""

    def test_schema_json_matches_dbml(self):
        """Verify committed docs/schema.json matches docs/ks_schema.dbml and the embedded DBML text. In: none. Out: None."""
        committed = json.loads(DEFAULT_SCHEMA_JSON_PATH.read_text(encoding="utf-8"))
        self.assertEqual(parse_dbml(DEFAULT_DBML_PATH.read_text(encoding="utf-8")), committed)
        self.assertEqual(parse_dbml(KS_SCHEMA_DBML), committed)
        self.assertEqual(len(committed["tables"]), 16)
        self.assertNotIn("base_price", committed["tables"]["menu_discounts"]["columns"])
        self.assertNotIn("final_price", committed["tables"]["menu_discounts"]["columns"])
        self.assertEqual(committed["enums"]["payment_method"], ["cash", "card", "voucher", "complimentary"])

    def test_uom_conversions(self):
        """Verify g<->kg, ml<->L, cl<->ml, cl<->L conversions and error on unknown pairs. In: none. Out: None."""
        self.assertAlmostEqual(convert_uom(250, "g", "kg"), 0.25)
        self.assertAlmostEqual(convert_uom(1.5, "kg", "g"), 1500.0)
        self.assertAlmostEqual(convert_uom(500, "ml", "L"), 0.5)
        self.assertAlmostEqual(convert_uom(2, "L", "ml"), 2000.0)
        self.assertAlmostEqual(convert_uom(33, "cl", "ml"), 330.0)
        self.assertAlmostEqual(convert_uom(10, "g", "g"), 10.0)
        with self.assertRaises(ValueError):
            convert_uom(10, "g", "L")


class TestDatacenterAndSchema(unittest.TestCase):
    """Tests for Datacenter validation, on-the-fly menu prices, atomic invoices and read-only SQL."""

    def setUp(self):
        """Create a temporary empty project for each test. In: none. Out: None."""
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.proj_dir = create_project(self.base, "TestEmpty", separator=";", demo=False)
        self.dc = Datacenter(self.proj_dir, separator=";")

    def tearDown(self):
        """Clean up temporary folder. In: none. Out: None."""
        self.tmp.cleanup()

    def test_all_16_core_tables_created_and_uom_seeded(self):
        """Verify all 16 core tables exist, uom_conversions is seeded, and empty tables start at id 1. In: none. Out: None."""
        self.assertEqual(set(self.dc.database.keys()), set(TABLE_ORDER))
        self.assertEqual(len(self.dc.database["uom_conversions"]), 8)
        for table in TABLE_ORDER:
            if table != "uom_conversions":
                self.assertEqual(self.dc.next_id(table), 1)

    def test_fk_validation_enum_and_money_rounding(self):
        """Verify FK checks, payment_method enum check, and 2-decimal money rounding. In: none. Out: None."""
        with self.assertRaises(ValueError):
            self.dc.insert_row("products", {"prod_name": "Bad", "prod_price": 5.0, "category_id": 99})

        cat = self.dc.insert_row("categories", {"cat_name": "Pizza", "color": "#E74C3C"})
        prod = self.dc.insert_row(
            "products",
            {"prod_name": "Margherita", "prod_price": 7.556, "category_id": cat["cat_id"]},
        )
        self.assertEqual(prod["prod_price"], 7.56)

        # Invalid payment_method enum rejected
        with self.assertRaises(ValueError):
            self.dc.insert_row(
                "invoices",
                {
                    "base_price": 7.56,
                    "total_discounts": 0.0,
                    "final_price": 7.56,
                    "ts_date": date(2026, 8, 20),
                    "ts_time": time(12, 0, 0),
                    "payment_method": "bitcoin",
                },
            )

    def test_compute_menu_prices_on_the_fly(self):
        """Verify menu base_price and final_price update immediately when product prices change. In: none. Out: None."""
        cat = self.dc.insert_row("categories", {"cat_name": "Pizza", "color": "#E74C3C"})
        p1 = self.dc.insert_row("products", {"prod_name": "Margherita", "prod_price": 7.50, "category_id": cat["cat_id"]})
        p2 = self.dc.insert_row("products", {"prod_name": "Coca", "prod_price": 2.50, "category_id": cat["cat_id"]})
        menu = self.dc.insert_row("menu_discounts", {"menu_name": "Combo", "discount_amount": 1.50})
        self.dc.insert_row("menu_rules", {"menu_id": menu["menu_id"], "prod_id": p1["prod_id"], "qty": 1})
        self.dc.insert_row("menu_rules", {"menu_id": menu["menu_id"], "prod_id": p2["prod_id"], "qty": 1})

        self.assertEqual(self.dc.compute_menu_prices(menu["menu_id"]), {"base_price": 10.0, "discount_amount": 1.5, "final_price": 8.5})

        # Update product price -> menu prices reflect new price immediately without stale CSV columns
        self.dc.update_row_by_pk("products", p1["prod_id"], {**p1, "prod_price": 8.50})
        self.assertEqual(self.dc.compute_menu_prices(menu["menu_id"]), {"base_price": 11.0, "discount_amount": 1.5, "final_price": 9.5})

    def test_soft_delete_and_reference_guard(self):
        """Verify referenced rows cannot be physically deleted but can be deactivated. In: none. Out: None."""
        cat = self.dc.insert_row("categories", {"cat_name": "Pizza", "color": "#E74C3C"})
        self.dc.insert_row("products", {"prod_name": "Margherita", "prod_price": 7.5, "category_id": cat["cat_id"]})
        self.assertTrue(self.dc.is_referenced("categories", cat["cat_id"]))
        with self.assertRaises(ValueError):
            self.dc.delete_row_by_pk("categories", cat["cat_id"])
        self.dc.set_active("categories", cat["cat_id"], False)
        is_act = self.dc.database["categories"].filter(self.dc.database["categories"]["cat_id"] == 1)["is_active"].item()
        self.assertFalse(is_act)

    def test_atomic_invoice_save_update_and_cascade_delete(self):
        """Verify atomic invoice insert, update, rollback on error and cascade delete_last_invoice. In: none. Out: None."""
        cat = self.dc.insert_row("categories", {"cat_name": "Pizza", "color": "#E74C3C"})
        prod = self.dc.insert_row("products", {"prod_name": "Margherita", "prod_price": 7.5, "category_id": cat["cat_id"]})

        with self.assertRaises(ValueError):
            self.dc.save_invoice_atomic(
                invoice={
                    "base_price": 7.5,
                    "total_discounts": 0.0,
                    "final_price": 7.5,
                    "ts_date": date(2026, 8, 20),
                    "ts_time": time(12, 0, 0),
                    "payment_method": "cash",
                },
                products_rows=[{"prod_id": 999, "qty": 1, "unit_price": 7.5}],
            )
        self.assertEqual(len(self.dc.database["invoices"]), 0)

        inv_id = self.dc.save_invoice_atomic(
            invoice={
                "base_price": 15.0,
                "total_discounts": 0.0,
                "final_price": 15.0,
                "ts_date": date(2026, 8, 20),
                "ts_time": time(12, 0, 0),
                "payment_method": "card",
                "customer_name": "Mario",
            },
            products_rows=[{"prod_id": prod["prod_id"], "qty": 2, "unit_price": 7.5}],
        )
        self.assertEqual(inv_id, 1)
        self.assertEqual(len(self.dc.database["orders_products"]), 1)

        deleted = self.dc.delete_last_invoice()
        self.assertEqual(deleted, 1)
        self.assertEqual(len(self.dc.database["invoices"]), 0)
        self.assertEqual(len(self.dc.database["orders_products"]), 0)

    def test_execute_select_is_read_only(self):
        """Verify execute_select allows SELECT and blocks mutating statements. In: none. Out: None."""
        self.dc.insert_row("categories", {"cat_name": "Pizza", "color": "#E74C3C"})
        res = self.dc.execute_select("SELECT cat_name FROM categories LIMIT 1")
        self.assertEqual(res["cat_name"].to_list(), ["Pizza"])
        with self.assertRaises(ValueError):
            self.dc.execute_select("DROP TABLE categories")


class TestProjectManagerAndDemo(unittest.TestCase):
    """Tests for documented demo dataset, merge_projects integer remapping and ProjectSettings."""

    def test_demo_project_matches_documented_counts(self):
        """Verify demo project creates exact documented entity counts. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            proj = create_project(tmp, "DemoCheck", separator=";", demo=True)
            dc = Datacenter(proj, separator=";")
            self.assertEqual(len(dc.database["categories"]), 3)
            self.assertEqual(len(dc.database["products"]), 10)
            self.assertEqual(len(dc.database["menu_discounts"]), 2)
            self.assertEqual(len(dc.database["voucher_types"]), 1)
            self.assertEqual(len(dc.database["ingredients"]), 6)
            self.assertEqual(len(dc.database["recipes"]), 3)
            self.assertEqual(len(dc.database["expenses"]), 2)
            self.assertEqual(len(dc.database["ingredients_inventory"]), 4)
            self.assertEqual(len(dc.database["invoices"]), 20)
            self.assertEqual(len(dc.database["uom_conversions"]), 8)

    def test_create_list_delete_and_merge_projects(self):
        """Verify merge_projects PK/FK remapping, uom deduplication, re-merge and delete. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            create_project(base, "Festa_A", separator=";", demo=True)
            create_project(base, "Festa_B", separator="|", demo=True)
            self.assertEqual(list_projects(base), ["Festa_A", "Festa_B"])

            merged_dir = merge_projects(base, ["Festa_A", "Festa_B"], "Festa_Unita", separator=";")
            merged_dc = Datacenter(merged_dir, separator=";")
            self.assertTrue(merged_dc.is_merged)
            self.assertEqual(merged_dc.database["projects"]["project_name"].to_list(), ["Festa_A", "Festa_B"])
            self.assertEqual(len(merged_dc.database["invoices"]), 40)
            self.assertEqual(len(merged_dc.database["products"]), 20)
            self.assertEqual(len(merged_dc.database["uom_conversions"]), 8)

            for table_name, spec in CORE_SCHEMA.items():
                df = merged_dc.database[table_name]
                for fk_col, (parent_table, parent_pk) in spec["fks"].items():
                    parent_ids = set(merged_dc.database[parent_table][parent_pk].to_list())
                    for val in df[fk_col].drop_nulls().to_list():
                        self.assertIn(val, parent_ids, f"Broken FK {table_name}.{fk_col}={val}")

            create_project(base, "Festa_C", separator=";", demo=True)
            remerged_dir = merge_projects(base, ["Festa_Unita", "Festa_C"], "Festa_Totale")
            remerged_dc = Datacenter(remerged_dir)
            self.assertEqual(
                remerged_dc.database["projects"]["project_name"].to_list(),
                ["Festa_A", "Festa_B", "Festa_C"],
            )
            self.assertEqual(len(remerged_dc.database["invoices"]), 60)

            delete_project(base, "Festa_C")
            self.assertNotIn("Festa_C", list_projects(base))

    def test_project_settings_and_printers(self):
        """Verify ProjectSettings persistence and cross-platform printer list safety. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            proj = create_project(tmp, "SettProj", separator="\t", demo=False)
            ps = ProjectSettings(proj)
            self.assertEqual(ps.get("csv_separator"), "\t")
            ps.update({"currency": "$", "receipt_copies": 2, "appearance_mode": "light"})
            reloaded = ProjectSettings(proj)
            self.assertEqual(reloaded.get("currency"), "$")
            self.assertEqual(reloaded.get("receipt_copies"), 2)
            self.assertEqual(reloaded.get("appearance_mode"), "light")
            self.assertIsInstance(list_available_printers(), list)


if __name__ == "__main__":
    unittest.main()
