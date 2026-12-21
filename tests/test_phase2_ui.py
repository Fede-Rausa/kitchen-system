"""Widget-level integration tests for Phase 2 UI (CassaScreen, DimensionsScreen, App) in isolated temp dirs."""

from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest
import customtkinter as ctk
from ks.datacenter.app_config import default_app_config, save_app_config
from ks.datacenter.project_manager import create_project
from ks.i18n.translator import get_language, t
from ks_main import App


def _make_isolated_app(tmp_dir: Path, demo: bool = True) -> tuple[App, Path]:
    """Create an App instance with isolated app_config.json and projects dir. In: tmp_dir (Path), demo (bool). Out: (App, project_dir)."""
    cfg_path = tmp_dir / "app_config.json"
    cfg = default_app_config(tmp_dir)
    save_app_config(cfg, cfg_path)

    proj_name = "Demo_Test" if demo else "Empty_Test"
    proj_dir = create_project(tmp_dir / "projects", proj_name, separator=";", demo=demo)

    app = App()
    app.withdraw()
    app.app_config = cfg
    app.open_project(proj_dir, initial_screen="cassa")
    app.update_idletasks()
    return app, proj_dir


class TestPhase2Widgets(unittest.TestCase):
    """End-to-end widget tests exercising real CassaScreen and DimensionsScreen controls."""

    def setUp(self):
        """Create isolated temp dir and App with Demo project. In: none. Out: None."""
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.app, self.proj_dir = _make_isolated_app(self.tmp_path, demo=True)
        self.app.show_screen("dimensions")
        self.app.show_screen("cassa")
        self.cassa = self.app.screens["cassa"]
        self.dims = self.app.screens["dimensions"]

    def tearDown(self):
        """Destroy Tk root and clean up temp dir. In: none. Out: None."""
        try:
            self.app.destroy()
        except Exception:
            pass
        self.tmp.cleanup()

    def test_bug01_and_bug02_layout_fixes(self):
        """Verify Products panel is visible on startup, tab switching isolates panels, and Confirm is pinned outside scroll. In: none. Out: None."""
        self.assertNotEqual(self.cassa.products_frame.grid_info(), {})
        self.assertEqual(self.cassa.menus_frame.grid_info(), {})
        self.assertEqual(self.cassa.vouchers_frame.grid_info(), {})

        self.cassa.on_tab_switch(t("pos.tab.menus"))
        self.assertEqual(self.cassa.products_frame.grid_info(), {})
        self.assertNotEqual(self.cassa.menus_frame.grid_info(), {})

        self.cassa.on_tab_switch(t("pos.tab.vouchers"))
        self.assertEqual(self.cassa.menus_frame.grid_info(), {})
        self.assertNotEqual(self.cassa.vouchers_frame.grid_info(), {})

        self.cassa.on_tab_switch(t("pos.tab.products"))
        self.assertNotEqual(self.cassa.products_frame.grid_info(), {})

        # Confirm button is pinned in actions frame, not inside a CTkScrollableFrame
        self.assertNotIsInstance(self.cassa.confirm_btn.master, ctk.CTkScrollableFrame)

        # BUG-04: Spinbox label wraps dynamically and aligns left
        sb = self.cassa.prod_spinboxes[1]
        self.assertEqual(sb.label.cget("anchor"), "w")
        self.app.update()
        self.assertGreater(int(sb.label.cget("wraplength")), 0)

        # BUG-05: Hidden invoice_search must never open a stray CTkToplevel dropdown at (0, 0)
        self.assertIsNone(self.cassa.invoice_search._dropdown)

    def test_scenario_1_new_order_and_clear(self):
        """Verify 1 Margherita + 1 Acqua = 9.00, leading-zero table '01', Asporto, confirm and clear. In: none. Out: None."""
        initial_count = len(self.app.dc.database["invoices"])
        self.cassa.prod_spinboxes[1].add(1)  # Margherita 7.50
        self.cassa.prod_spinboxes[7].add(1)  # Acqua 1.50
        self.assertEqual(self.cassa.total_var.get(), "€ 9.00")

        self.cassa.table_combo.set("01")
        self.cassa.payment_combo.set(t("payment.cash"))
        self.cassa.on_confirm_click()

        self.assertEqual(len(self.app.dc.database["invoices"]), initial_count + 1)
        last_inv = self.app.dc.database["invoices"].tail(1).to_dicts()[0]
        self.assertEqual(last_inv["final_price"], 9.00)
        self.assertEqual(last_inv["table_id"], "01")
        self.assertEqual(last_inv["payment_method"], "cash")
        self.assertEqual(self.cassa.items_var.get(), "0")

        # Update mode without a loaded invoice keeps Confirm disabled and does not save
        self.cassa.on_mode_change(t("pos.mode.update"))
        self.cassa.prod_spinboxes[1].add(1)
        self.assertEqual(self.cassa.confirm_btn.cget("state"), "disabled")
        self.cassa.on_confirm_click()
        self.assertEqual(len(self.app.dc.database["invoices"]), initial_count + 1)

        # Clear does not write
        self.cassa.on_mode_change(t("pos.mode.new"))
        self.cassa.prod_spinboxes[1].add(1)
        self.cassa.table_combo.set("Asporto")
        self.cassa.on_clear_click()
        self.assertEqual(len(self.app.dc.database["invoices"]), initial_count + 1)

    def test_scenario_2_phantom_menus_and_manual_override(self):
        """Verify 2 Margherite + 1 Coca Cola applies 1 menu (-1.50 -> 16.00), dropping Coca resets menu, manual + autofill. In: none. Out: None."""
        self.cassa.prod_spinboxes[1].set(2)
        self.cassa.prod_spinboxes[6].set(1)
        self.cassa.on_product_qty_changed()
        self.assertEqual(self.cassa.subtotal_var.get(), "€ 17.50")
        self.assertEqual(int(self.cassa.menu_spinboxes[1].get()), 1)
        self.assertEqual(self.cassa.total_var.get(), "€ 16.00")
        self.assertIn("(1)", self.cassa.tab_badge_var.get())

        self.cassa.prod_spinboxes[6].set(0)
        self.cassa.on_product_qty_changed()
        self.assertEqual(int(self.cassa.menu_spinboxes[1].get()), 0)
        self.assertEqual(self.cassa.total_var.get(), "€ 15.00")
        self.assertEqual(self.cassa.tab_badge_var.get(), "")

        # Manual override then re-enable autofill
        self.cassa.autofill_var.set(False)
        self.cassa.menu_spinboxes[1].set(1)
        self.cassa.on_menu_or_voucher_changed()
        self.assertEqual(self.cassa.total_var.get(), "€ 13.50")

        self.cassa.autofill_var.set(True)
        self.cassa.on_autofill_toggle()
        self.assertEqual(int(self.cassa.menu_spinboxes[1].get()), 0)
        self.assertEqual(self.cassa.total_var.get(), "€ 15.00")

    def test_scenario_3_vouchers_use_and_buy(self):
        """Verify redeeming and buying vouchers separately writes orders_voucher_used and orders_voucher_sold. In: none. Out: None."""
        # Use voucher: 1 Margherita (7.50) - 5.00 = 2.50
        self.cassa.prod_spinboxes[1].add(1)
        self.cassa.v_used_spinboxes[1].add(1)
        self.assertEqual(self.cassa.total_var.get(), "€ 2.50")
        self.cassa.on_confirm_click()
        self.assertGreaterEqual(len(self.app.dc.database["orders_voucher_used"]), 2)

        # Buy voucher alone: 0 products + 1 voucher = 5.00
        self.cassa.v_sold_spinboxes[1].add(1)
        self.assertEqual(self.cassa.confirm_btn.cget("state"), "normal")
        self.assertEqual(self.cassa.total_var.get(), "€ 5.00")
        self.cassa.on_confirm_click()
        self.assertGreaterEqual(len(self.app.dc.database["orders_voucher_sold"]), 4)

    def test_scenario_4_staff_complimentary_and_reload(self):
        """Verify order_as_voucher sets total to 0.00 (OMAGGIO) and reloads with flag active. In: none. Out: None."""
        self.cassa.prod_spinboxes[1].add(1)
        self.cassa.as_voucher_var.set(True)
        self.cassa.update_totals_ui()
        self.assertEqual(self.cassa.subtotal_var.get(), "€ 7.50")
        self.assertEqual(self.cassa.discounts_var.get(), "-€ 7.50")
        self.assertIn("0.00", self.cassa.total_var.get())
        self.cassa.on_confirm_click()

        new_id = max(r["invoice_id"] for r in self.app.dc.get_table_dicts("invoices"))
        self.cassa.on_mode_change(t("pos.mode.update"))
        self.cassa.invoice_search.set(str(new_id).zfill(3))
        self.cassa.on_load_invoice_click()
        self.assertTrue(self.cassa.as_voucher_var.get())
        self.assertEqual(int(self.cassa.prod_spinboxes[1].get()), 1)

    def test_scenario_5_and_6_live_price_update_historical_snapshot_and_soft_delete(self):
        """Verify price edit updates Cassa live, keeps historical price on old invoice, and soft-delete hides only from new orders. In: none. Out: None."""
        # Save invoice #21 with 1 Margherita @ 7.50
        self.cassa.prod_spinboxes[1].add(1)
        self.cassa.on_confirm_click()
        inv_id = max(r["invoice_id"] for r in self.app.dc.get_table_dicts("invoices"))

        # Edit Margherita price to 8.50 in DimensionsScreen
        prod_tab = self.dims.tabs["dim.tab.products"]
        margherita_entry = next(e for e in prod_tab.row_entries if e["pk"] == 1)
        margherita_entry["price"].delete(0, "end")
        margherita_entry["price"].insert(0, "8.50")
        prod_tab.on_save_click()

        # New order sees 8.50
        self.assertEqual(self.cassa.active_prices[1], 8.50)

        # Load old invoice -> still 7.50; add Acqua 1.50 -> 9.00, update preserves same ID
        self.cassa.on_mode_change(t("pos.mode.update"))
        self.cassa.invoice_search.set(str(inv_id).zfill(3))
        self.cassa.on_load_invoice_click()
        self.assertEqual(self.cassa.active_prices[1], 7.50)
        self.cassa.prod_spinboxes[7].add(1)
        self.assertEqual(self.cassa.total_var.get(), "€ 9.00")
        self.cassa.on_confirm_click()
        bundle = self.app.dc.get_invoice_bundle(inv_id)
        self.assertEqual(bundle["invoice"]["final_price"], 9.00)
        self.assertEqual(len(bundle["orders_products"]), 2)

        # Soft-delete Margherita -> absent from new orders, present when loading old invoice
        margherita_entry = next(e for e in prod_tab.row_entries if e["pk"] == 1)
        margherita_entry["active_var"].set(False)
        prod_tab.on_save_click()
        self.assertNotIn(1, self.cassa.prod_spinboxes)

        self.cassa.on_mode_change(t("pos.mode.update"))
        self.cassa.invoice_search.set(str(inv_id).zfill(3))
        self.cassa.on_load_invoice_click()
        self.assertIn(1, self.cassa.prod_spinboxes)
        self.assertEqual(self.cassa.active_prices[1], 7.50)

        # Dimensions tab has all 7 sections instantiated cleanly
        self.assertEqual(len(self.dims.tabs), 6)
        self.assertIsNotNone(self.dims.expenses_tab)
        self.assertIsNotNone(self.dims.inventory_tab)

    def test_scenario_7_delete_last_invoice_cascade(self):
        """Verify delete_last_invoice removes only the last invoice and all 4 child tables. In: none. Out: None."""
        # Create order A
        self.cassa.prod_spinboxes[7].add(1)
        self.cassa.on_confirm_click()
        id_a = max(r["invoice_id"] for r in self.app.dc.get_table_dicts("invoices"))

        # Create order B with product + menu + voucher used + voucher sold
        self.cassa.prod_spinboxes[1].add(1)
        self.cassa.prod_spinboxes[6].add(1)
        self.cassa.v_used_spinboxes[1].add(1)
        self.cassa.v_sold_spinboxes[1].add(1)
        self.cassa.on_confirm_click()
        id_b = max(r["invoice_id"] for r in self.app.dc.get_table_dicts("invoices"))
        self.assertEqual(id_b, id_a + 1)

        # BUG-03: Deleting the selected invoice clears stale invoice_search text
        self.cassa.on_mode_change(t("pos.mode.update"))
        self.cassa.invoice_search.set(str(id_b).zfill(3))
        deleted = self.app.dc.delete_last_invoice()
        self.cassa.on_clear_click()
        self.assertEqual(deleted, id_b)
        self.assertEqual(self.cassa.invoice_search.get(), "")
        self.assertIsNone(self.app.dc.get_invoice_bundle(id_b))
        self.assertIsNotNone(self.app.dc.get_invoice_bundle(id_a))

    def test_delete_last_invoice_failure_does_not_show_success(self):
        """Verify on_delete_last_click shows error and skips success status when delete_last_invoice raises. In: none. Out: None."""
        from unittest.mock import MagicMock, patch
        import ks.ui.ks_cassa as ks_cassa_mod

        self.cassa.status_var.set("")
        confirm_dlg = MagicMock()
        confirm_dlg.get.return_value = t("common.ok")
        error_dlg = MagicMock()

        with (
            patch.object(ks_cassa_mod, "CTkMessagebox", side_effect=[confirm_dlg, error_dlg]) as msg_cls,
            patch.object(self.app.dc, "delete_last_invoice", side_effect=RuntimeError("uncertain CSV files: invoices.csv")),
        ):
            self.cassa.on_delete_last_click()

        self.assertEqual(self.cassa.status_var.get(), "")
        self.assertEqual(msg_cls.call_count, 2)
        self.assertEqual(msg_cls.call_args_list[1].kwargs.get("title"), t("common.error"))
        self.assertIn("invoices.csv", msg_cls.call_args_list[1].kwargs.get("message", ""))

    def test_scenario_8_and_9_i18n_and_limits(self):
        """Verify IT/EN switch, confirm disabled at 0, clamped extra discount, and expired voucher exclusion. In: none. Out: None."""
        # Confirm disabled when empty
        self.assertEqual(self.cassa.confirm_btn.cget("state"), "disabled")

        # Extra discount > price clamps to 0.00
        self.cassa.prod_spinboxes[7].add(1)  # 1.50
        self.cassa.special_disc_entry.delete(0, "end")
        self.cassa.special_disc_entry.insert(0, "2.00")
        self.cassa.update_totals_ui()
        self.assertEqual(self.cassa.total_var.get(), "€ 0.00")

        # Switch IT -> EN -> IT
        self.app.set_language("en", stay_on="cassa")
        self.assertEqual(get_language(), "en")
        self.assertEqual(self.app.screens["cassa"].confirm_btn.cget("text"), "CONFIRM ORDER")
        self.app.set_language("it", stay_on="cassa")
        self.assertEqual(self.app.screens["cassa"].confirm_btn.cget("text"), "CONFERMA ORDINE")

        # Expired voucher (yesterday) excluded from Cassa
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        self.app.show_screen("dimensions")
        v_tab = self.app.screens["dimensions"].tabs["dim.tab.vouchers"]
        v_entry = v_tab.row_entries[0]
        v_entry["exp"].delete(0, "end")
        v_entry["exp"].insert(0, yesterday)
        v_tab.on_save_click()
        self.assertNotIn(1, self.app.screens["cassa"].v_used_spinboxes)
        self.assertNotIn(1, self.app.screens["cassa"].v_sold_spinboxes)

    def test_scenario_9_empty_project_guided_state(self):
        """Verify empty project shows guided empty state in Cassa and allows creating category then product immediately. In: none. Out: None."""
        tmp2 = tempfile.TemporaryDirectory()
        try:
            app2, _ = _make_isolated_app(Path(tmp2.name), demo=False)
            cassa2 = app2.screens["cassa"]
            self.assertEqual(len(cassa2.prod_spinboxes), 0)
            self.assertEqual(cassa2.confirm_btn.cget("state"), "disabled")

            app2.show_screen("dimensions")
            dims2 = app2.screens["dimensions"]
            cat_tab = dims2.tabs["dim.tab.categories"]
            cat_tab.on_add_click()
            cat_tab.row_entries[0]["name"].insert(0, "Predefinita")
            cat_tab.on_save_click()

            prod_tab = dims2.tabs["dim.tab.products"]
            self.assertTrue(prod_tab.can_add_row())
            prod_tab.on_add_click()
            prod_tab.row_entries[0]["name"].insert(0, "Acqua")
            prod_tab.row_entries[0]["price"].delete(0, "end")
            prod_tab.row_entries[0]["price"].insert(0, "1.50")
            prod_tab.on_save_click()

            self.assertEqual(len(app2.dc.get_table_dicts("products")), 1)
            self.assertIn(1, cassa2.prod_spinboxes)
            app2.destroy()
        finally:
            tmp2.cleanup()

    def test_s2a_special_discount_validation(self):
        """Verify shared special_discount validation across preview and confirm: valid, zero, empty, non-numeric, non-finite, and negative. In: none. Out: None."""
        from unittest.mock import patch
        import ks.ui.ks_cassa as ks_cassa_mod

        self.cassa.prod_spinboxes[1].add(1)  # 7.50
        initial_invoices = len(self.app.dc.get_table_dicts("invoices"))

        # Valid formats (dot, comma, zero, empty)
        for raw, expected_disc, expected_total in [
            ("2.50", "-€ 2.50", "€ 5.00"),
            ("1,25", "-€ 1.25", "€ 6.25"),
            ("0", "-€ 0.00", "€ 7.50"),
            ("0.00", "-€ 0.00", "€ 7.50"),
            ("", "-€ 0.00", "€ 7.50"),
            ("   ", "-€ 0.00", "€ 7.50"),
        ]:
            self.cassa.special_disc_entry.delete(0, "end")
            self.cassa.special_disc_entry.insert(0, raw)
            self.cassa.update_totals_ui()
            self.assertEqual(self.cassa.discounts_var.get(), expected_disc)
            self.assertEqual(self.cassa.total_var.get(), expected_total)
            self.assertEqual(self.cassa.confirm_btn.cget("state"), "normal")

        # Invalid inputs: non-numeric, non-finite, negative
        for bad_raw in ["abc", "12a", "nan", "NaN", "inf", "-inf", "-1", "-0.01"]:
            self.cassa.special_disc_entry.delete(0, "end")
            self.cassa.special_disc_entry.insert(0, bad_raw)
            self.cassa.update_totals_ui()
            self.assertEqual(self.cassa.discounts_var.get(), t("pos.error.invalid_discount"))
            self.assertEqual(self.cassa.total_var.get(), "--")
            self.assertEqual(self.cassa.status_var.get(), t("pos.error.invalid_discount"))
            self.assertEqual(self.cassa.confirm_btn.cget("state"), "disabled")

            with patch.object(ks_cassa_mod, "CTkMessagebox") as msg_cls:
                self.cassa.on_confirm_click()

            self.assertEqual(msg_cls.call_count, 1)
            self.assertEqual(msg_cls.call_args.kwargs.get("message"), t("pos.error.invalid_discount"))
            self.assertEqual(self.cassa.special_disc_entry.get(), bad_raw)
            self.assertEqual(int(self.cassa.prod_spinboxes[1].get()), 1)
            self.assertEqual(len(self.app.dc.get_table_dicts("invoices")), initial_invoices)

        # Fixing back to valid clears the invalid-discount status and re-enables confirm
        self.cassa.special_disc_entry.delete(0, "end")
        self.cassa.special_disc_entry.insert(0, "1.50")
        self.cassa.update_totals_ui()
        self.assertEqual(self.cassa.discounts_var.get(), "-€ 1.50")
        self.assertEqual(self.cassa.total_var.get(), "€ 6.00")
        self.assertEqual(self.cassa.status_var.get(), "")
        self.assertEqual(self.cassa.confirm_btn.cget("state"), "normal")

    def test_o1_reset_without_widget_rebuild_and_preserve_on_save_error(self):
        """Verify O1: two consecutive orders reuse widgets (0 extra rebuilds), price updates rebuild, and failed save preserves form. In: none. Out: None."""
        from unittest.mock import patch
        import ks.ui.ks_cassa as ks_cassa_mod

        self.assertEqual(self.cassa._catalog_rebuild_count, 1)
        initial_sb = self.cassa.prod_spinboxes[1]

        # Order 1
        self.cassa.prod_spinboxes[1].add(2)
        self.cassa.on_confirm_click()
        self.assertEqual(self.cassa._catalog_rebuild_count, 1)
        self.assertIs(self.cassa.prod_spinboxes[1], initial_sb)
        self.assertEqual(int(self.cassa.prod_spinboxes[1].get()), 0)

        # Order 2 (does not carry over order 1 quantities, still 0 extra rebuilds)
        self.cassa.prod_spinboxes[6].add(1)
        self.cassa.on_confirm_click()
        self.assertEqual(self.cassa._catalog_rebuild_count, 1)
        self.assertEqual(int(self.cassa.prod_spinboxes[6].get()), 0)

        # Failed save preserves form
        self.cassa.prod_spinboxes[1].add(1)
        self.cassa.customer_entry.insert(0, "NonCancellare")
        with (
            patch.object(ks_cassa_mod, "CTkMessagebox") as msg_cls,
            patch.object(self.app.dc, "save_invoice_atomic", side_effect=OSError("disk error")),
        ):
            self.cassa.on_confirm_click()
        self.assertEqual(msg_cls.call_count, 1)
        self.assertEqual(int(self.cassa.prod_spinboxes[1].get()), 1)
        self.assertEqual(self.cassa.customer_entry.get(), "NonCancellare")

        # Price update in Dimensions triggers rebuild and updates Cassa label
        self.app.dc.update_row_by_pk(
            "products",
            1,
            {"prod_name": "Margherita", "prod_price": 8.25, "category_id": 1, "is_active": True},
        )
        self.app.on_dimensions_updated()
        self.assertEqual(self.cassa._catalog_rebuild_count, 2)
        self.assertIn("8.25", self.cassa.prod_spinboxes[1].text)

    def test_empty_project_product_creates_generale_only_on_save(self):
        """Verify adding a product with no categories defaults to 'Generale' only when saved, and omits 'Generale' when categories exist. In: none. Out: None."""
        tmp2 = tempfile.TemporaryDirectory()
        try:
            app2, _ = _make_isolated_app(Path(tmp2.name), demo=False)
            app2.show_screen("dimensions")
            dims2 = app2.screens["dimensions"]
            prod_tab = dims2.tabs["dim.tab.products"]

            # 1. Add product then reset/cancel -> no category created
            prod_tab.on_add_click()
            self.assertEqual(prod_tab.row_entries[0]["category"].get(), "Generale")
            prod_tab.reload()
            self.assertEqual(len(app2.dc.get_table_dicts("categories")), 0)

            # 2. Add product and save -> 'Generale' created automatically
            prod_tab.on_add_click()
            prod_tab.row_entries[0]["name"].insert(0, "Acqua")
            prod_tab.row_entries[0]["price"].delete(0, "end")
            prod_tab.row_entries[0]["price"].insert(0, "1.50")
            prod_tab.on_save_click()

            cats = app2.dc.get_table_dicts("categories")
            self.assertEqual([c["cat_name"] for c in cats], ["Generale"])
            prods = app2.dc.get_table_dicts("products")
            self.assertEqual(len(prods), 1)
            self.assertEqual(prods[0]["category_id"], cats[0]["cat_id"])
            app2.destroy()
        finally:
            tmp2.cleanup()

        # 3. Project with 'Panini' and 'Bibite' -> dropdown offers only those, no 'Generale'
        tmp3 = tempfile.TemporaryDirectory()
        try:
            app3, _ = _make_isolated_app(Path(tmp3.name), demo=False)
            app3.dc.insert_row("categories", {"cat_name": "Panini", "color": "#E74C3C", "is_active": True})
            app3.dc.insert_row("categories", {"cat_name": "Bibite", "color": "#3498DB", "is_active": True})
            app3.show_screen("dimensions")
            prod_tab3 = app3.screens["dimensions"].tabs["dim.tab.products"]
            prod_tab3.on_add_click()
            vals = prod_tab3.row_entries[0]["category"].cget("values")
            self.assertEqual(vals, ["Panini (#1)", "Bibite (#2)"])
            self.assertNotIn("Generale", vals)
            app3.destroy()
        finally:
            tmp3.cleanup()

    def test_delete_product_then_delete_category_with_unsaved_warning(self):
        """Verify deleting a category warns if Products has unsaved deletion, and succeeds once Products is saved. In: none. Out: None."""
        from unittest.mock import patch
        import ks.ui.ks_dimensions as ks_dim_mod

        tmp2 = tempfile.TemporaryDirectory()
        try:
            app2, _ = _make_isolated_app(Path(tmp2.name), demo=False)
            cat = app2.dc.insert_row("categories", {"cat_name": "Prova", "color": "#3B8ED0", "is_active": True})
            app2.dc.insert_row("products", {"prod_name": "Panino", "prod_price": 5.0, "category_id": cat["cat_id"], "is_active": True})
            app2.show_screen("dimensions")
            dims2 = app2.screens["dimensions"]
            cat_tab = dims2.tabs["dim.tab.categories"]
            prod_tab = dims2.tabs["dim.tab.products"]

            # Delete product without saving yet -> deleting category warns about unsaved Products tab
            prod_tab.remove_entry(prod_tab.row_entries[0])
            with patch.object(ks_dim_mod, "CTkMessagebox") as msg_cls:
                cat_tab.remove_entry(cat_tab.row_entries[0])
            self.assertEqual(msg_cls.call_count, 1)
            self.assertIn(t("dim.tab.products"), msg_cls.call_args.kwargs.get("message", ""))

            # Save Products -> now category can be deleted and saved
            prod_tab.on_save_click()
            cat_tab.remove_entry(cat_tab.row_entries[0])
            cat_tab.on_save_click()
            self.assertEqual(len(app2.dc.get_table_dicts("categories")), 0)
            app2.destroy()
        finally:
            tmp2.cleanup()

    def test_s2b_typed_spinbox_quantity_validation(self):
        """Verify S2b: typed spinbox integer & [min, max] validation (incl. dynamic voucher max), no silent clamping, and combined block with invalid discount. In: none. Out: None."""
        from unittest.mock import patch
        import ks.ui.ks_cassa as ks_cassa_mod

        # Add a product-scoped voucher (max usable == qty of prod 1) so dynamic sb.max is exercised
        pv = self.app.dc.insert_row(
            "voucher_types",
            {
                "voucher_name": "Buono Margherita",
                "voucher_type": "product",
                "prod_id": 1,
                "price": 7.5,
                "value": 7.5,
                "printer_template": "default_voucher.json",
                "is_active": True,
            },
        )
        pvid = int(pv["voucher_id"])
        self.app.on_dimensions_updated()

        sb_prod = self.cassa.prod_spinboxes[1]
        sb_menu = self.cassa.menu_spinboxes[1]
        sb_vused = self.cassa.v_used_spinboxes[pvid]
        sb_vsold = self.cassa.v_sold_spinboxes[1]

        # Valid boundary values: 200 for product, 100 for menu & voucher sold, dynamic max for product-scoped voucher
        sb_prod.entry.delete(0, "end")
        sb_prod.entry.insert(0, "200")
        self.cassa.on_product_qty_changed()
        self.assertEqual(self.cassa.qty_error_var.get(), "")
        self.assertEqual(sb_vused.max, 200)

        sb_prod.entry.delete(0, "end")
        sb_prod.entry.insert(0, "2")
        self.cassa.on_product_qty_changed()
        self.assertEqual(sb_vused.max, 2)

        sb_menu.entry.delete(0, "end")
        sb_menu.entry.insert(0, "100")
        sb_vsold.entry.delete(0, "end")
        sb_vsold.entry.insert(0, "100")
        sb_vused.entry.delete(0, "end")
        sb_vused.entry.insert(0, "2")
        self.cassa.on_menu_or_voucher_changed()
        self.assertEqual(self.cassa.qty_error_var.get(), "")
        self.assertEqual(self.cassa.confirm_btn.cget("state"), "normal")

        # Invalid typed values: preserve typed text, name the field, block confirm and saving
        initial_invoices = len(self.app.dc.get_table_dicts("invoices"))
        invalid_cases = [
            (sb_prod, "201", "Margherita", self.cassa.on_product_qty_changed),
            (sb_prod, "-1", "Margherita", self.cassa.on_product_qty_changed),
            (sb_prod, "1.5", "Margherita", self.cassa.on_product_qty_changed),
            (sb_prod, "abc", "Margherita", self.cassa.on_product_qty_changed),
            (sb_prod, "", "Margherita", self.cassa.on_product_qty_changed),
            (sb_prod, "nan", "Margherita", self.cassa.on_product_qty_changed),
            (sb_menu, "101", "Menu Pizza + Bibita", self.cassa.on_menu_or_voucher_changed),
            (sb_vused, "3", "Buono Margherita", self.cassa.on_menu_or_voucher_changed),
        ]
        for sb, bad_text, expected_field, trigger_fn in invalid_cases:
            # Reset all spinboxes to valid baseline before each check
            sb_prod.set(2)
            sb_menu.set(0)
            sb_vsold.set(0)
            sb_vused.set(0)
            self.cassa.on_product_qty_changed()

            sb.entry.delete(0, "end")
            sb.entry.insert(0, bad_text)
            trigger_fn()

            self.assertEqual(sb.entry.get(), bad_text)
            self.assertIn(expected_field, self.cassa.qty_error_var.get())
            self.assertEqual(self.cassa.total_var.get(), "--")
            self.assertEqual(self.cassa.confirm_btn.cget("state"), "disabled")

            with patch.object(ks_cassa_mod, "CTkMessagebox") as msg_cls:
                self.cassa.on_confirm_click()
            self.assertEqual(msg_cls.call_count, 1)
            self.assertIn(expected_field, msg_cls.call_args.kwargs.get("message", ""))
            self.assertEqual(sb.entry.get(), bad_text)
            self.assertEqual(len(self.app.dc.get_table_dicts("invoices")), initial_invoices)

        # Fixing quantity while special_discount is STILL invalid keeps Confirm disabled
        sb_vused.set(0)
        sb_prod.entry.delete(0, "end")
        sb_prod.entry.insert(0, "1")
        self.cassa.special_disc_entry.delete(0, "end")
        self.cassa.special_disc_entry.insert(0, "-5")
        self.cassa.on_product_qty_changed()
        self.assertEqual(self.cassa.qty_error_var.get(), "")
        self.assertEqual(self.cassa.discounts_var.get(), t("pos.error.invalid_discount"))
        self.assertEqual(self.cassa.confirm_btn.cget("state"), "disabled")

        # Fixing special_discount re-enables Confirm and + / - continue to work
        self.cassa.special_disc_entry.delete(0, "end")
        self.cassa.special_disc_entry.insert(0, "0.00")
        self.cassa.update_totals_ui()
        self.assertEqual(self.cassa.confirm_btn.cget("state"), "normal")
        sb_prod.add(1)
        self.assertEqual(int(sb_prod.get()), 2)

    def test_s1b_open_project_unreadable_settings_preserves_active_project_and_file(self):
        """Verify S1b: opening a project with unreadable settings.json shows warning without altering the file or active project, while valid projects open normally. In: none. Out: None."""
        from unittest.mock import patch
        import ks_main as ks_main_mod

        prev_dir = self.app.active_project_dir
        prev_settings = self.app.project_settings
        prev_dc = self.app.dc
        prev_cassa = self.app.screens["cassa"]

        bad_proj = create_project(self.proj_dir.parent, "BadSettProj", separator=";", demo=False)
        bad_settings = bad_proj / "json" / "settings.json"
        corrupt_text = "{corrupt json"
        bad_settings.write_text(corrupt_text, encoding="utf-8")

        with patch.object(ks_main_mod, "CTkMessagebox") as msg_cls:
            self.app.open_project(bad_proj)

        self.assertEqual(msg_cls.call_count, 1)
        self.assertEqual(
            msg_cls.call_args.kwargs.get("message"),
            "Impossibile aprire il progetto: il file delle impostazioni non è leggibile. Il file non è stato modificato.",
        )
        self.assertEqual(bad_settings.read_text(encoding="utf-8"), corrupt_text)
        self.assertEqual(self.app.active_project_dir, prev_dir)
        self.assertIs(self.app.project_settings, prev_settings)
        self.assertIs(self.app.dc, prev_dc)
        self.assertIs(self.app.screens["cassa"], prev_cassa)

        # Valid project still opens normally
        good_proj = create_project(self.proj_dir.parent, "GoodProj", separator=";", demo=False)
        self.app.open_project(good_proj)
        self.assertEqual(self.app.active_project_dir, good_proj)

    def test_currency_change_updates_cassa_and_dimensions_without_losing_state(self):
        """Verify changing currency in Settings updates Cassa & Dimensioni symbols immediately while preserving ongoing order and unsaved Dimensioni edits. In: none. Out: None."""
        orig_cassa = self.cassa
        self.cassa.prod_spinboxes[1].add(1)  # 7.50
        self.cassa.customer_entry.insert(0, "Mario")

        self.app.show_screen("dimensions")
        dims = self.app.screens["dimensions"]
        menu_tab = dims.tabs["dim.tab.menus"]
        menu_tab.row_entries[0]["name"].insert("end", " X")
        menu_tab.mark_dirty()

        self.app.show_screen("settings")
        sett = self.app.screens["settings"]
        sett.currency_combo.set("$")
        sett.on_save_click()

        # Same screen instances (workspace not rebuilt)
        self.assertIs(self.app.screens["cassa"], orig_cassa)
        self.assertIs(self.app.screens["dimensions"], dims)

        # Cassa updated currency without losing quantities, customer, or converting amounts
        self.assertIn("$ 7.50", self.cassa.prod_spinboxes[1].text)
        self.assertEqual(self.cassa.subtotal_var.get(), "$ 7.50")
        self.assertEqual(self.cassa.total_var.get(), "$ 7.50")
        self.assertEqual(int(self.cassa.prod_spinboxes[1].get()), 1)
        self.assertEqual(self.cassa.customer_entry.get(), "Mario")

        # Dimensioni updated currency in preview while preserving dirty unsaved edit
        self.assertIn("$", menu_tab.row_entries[0]["preview_label"].cget("text"))
        self.assertTrue(menu_tab.dirty)
        self.assertTrue(menu_tab.row_entries[0]["name"].get().endswith(" X"))

    def test_block2_dirty_menu_preview_consecutive_historical_and_failed_generale(self):
        """Verify Block 2: dirty menu preview updates on product price save, consecutive historical invoice loads reset stale discounts, and failed product save does not leave empty 'Generale'. In: none. Out: None."""
        from datetime import date, time
        from unittest.mock import patch
        import ks.ui.ks_dimensions as ks_dim_mod

        # 1. Dirty Menu tab preview updates when product price is saved
        self.app.show_screen("dimensions")
        dims = self.app.screens["dimensions"]
        menu_tab = dims.tabs["dim.tab.menus"]
        prod_tab = dims.tabs["dim.tab.products"]
        menu_tab.row_entries[0]["name"].insert("end", " (draft)")
        menu_tab.mark_dirty()
        prod_tab.row_entries[0]["price"].delete(0, "end")
        prod_tab.row_entries[0]["price"].insert(0, "8.50")
        prod_tab.on_save_click()
        self.assertEqual(menu_tab.row_entries[0]["preview_label"].cget("text"), "€ 11.00 → € 9.50")
        self.assertTrue(menu_tab.dirty)

        # 2. Consecutive historical invoice loads do not leak stale menu discounts
        inv_old = self.app.dc.save_invoice_atomic(
            invoice={"base_price": 10.0, "total_discounts": 4.0, "final_price": 6.0, "ts_date": date(2026, 8, 20), "ts_time": time(12, 0), "payment_method": "cash"},
            products_rows=[{"prod_id": 1, "qty": 1, "unit_price": 7.5}, {"prod_id": 6, "qty": 1, "unit_price": 2.5}],
            menu_rows=[{"menu_id": 1, "qty": 1, "unit_discount": 4.0}],
        )
        inv_new = self.app.dc.save_invoice_atomic(
            invoice={"base_price": 10.0, "total_discounts": 1.5, "final_price": 8.5, "ts_date": date(2026, 8, 21), "ts_time": time(12, 0), "payment_method": "cash"},
            products_rows=[{"prod_id": 1, "qty": 1, "unit_price": 7.5}, {"prod_id": 6, "qty": 1, "unit_price": 2.5}],
            menu_rows=[],
        )
        self.cassa.on_mode_change(t("pos.mode.update"))
        self.cassa.invoice_search.set(str(inv_old).zfill(3))
        self.cassa.on_load_invoice_click()
        self.assertEqual(self.cassa.historical_menu_discounts[1], 4.0)

        self.cassa.invoice_search.set(str(inv_new).zfill(3))
        self.cassa.on_load_invoice_click()
        self.assertEqual(self.cassa.historical_menu_discounts[1], 1.5)

        # 3. Failed save of first product in empty project does not leave empty 'Generale'
        tmp2 = tempfile.TemporaryDirectory()
        try:
            app2, _ = _make_isolated_app(Path(tmp2.name), demo=False)
            app2.show_screen("dimensions")
            ptab2 = app2.screens["dimensions"].tabs["dim.tab.products"]
            ptab2.on_add_click()
            ptab2.row_entries[0]["name"].insert(0, "Acqua")
            ptab2.row_entries[0]["price"].delete(0, "end")
            ptab2.row_entries[0]["price"].insert(0, "1.50")
            ptab2.on_add_click()  # second row has empty name -> fails validation
            with patch.object(ks_dim_mod, "CTkMessagebox"):
                ptab2.on_save_click()
            self.assertEqual(len(app2.dc.get_table_dicts("categories")), 0)
            self.assertEqual(len(app2.dc.get_table_dicts("products")), 0)
            app2.destroy()
        finally:
            tmp2.cleanup()


if __name__ == "__main__":
    unittest.main()
