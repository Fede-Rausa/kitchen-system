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
        """Verify empty project shows guided empty state in Cassa. In: none. Out: None."""
        tmp2 = tempfile.TemporaryDirectory()
        try:
            app2, _ = _make_isolated_app(Path(tmp2.name), demo=False)
            cassa2 = app2.screens["cassa"]
            self.assertEqual(len(cassa2.prod_spinboxes), 0)
            self.assertEqual(cassa2.confirm_btn.cget("state"), "disabled")
            app2.destroy()
        finally:
            tmp2.cleanup()


if __name__ == "__main__":
    unittest.main()
