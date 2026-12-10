"""Automated no-GUI tests for Phase 2 (POS logic, phantom menus, vouchers, historical prices, recipe costs)."""

from datetime import date
from pathlib import Path
import tempfile
import unittest
from ks.datacenter.ks_datacenter import Datacenter
from ks.datacenter.pos_logic import (
    compute_invoice_totals,
    compute_phantom_menus,
    compute_recipe_cost,
    is_voucher_valid_on_date,
    resolve_update_prices,
    validate_voucher_usage,
)
from ks.datacenter.project_manager import create_project


class TestPosLogic(unittest.TestCase):
    """Pure unit tests for Module 5 POS rules and Module 4 recipe cost."""

    def test_phantom_menu_priority_picks_higher_discount_first(self):
        """Verify phantom-order algorithm prioritizes higher discount_amount when menus compete for the same product. In: none. Out: None."""
        menus = [
            {"menu_id": 1, "menu_name": "Small", "discount_amount": 1.50},
            {"menu_id": 2, "menu_name": "Full", "discount_amount": 4.00},
        ]
        rules = [
            {"menu_id": 1, "prod_id": 1, "qty": 1},
            {"menu_id": 1, "prod_id": 2, "qty": 1},
            {"menu_id": 2, "prod_id": 1, "qty": 1},
            {"menu_id": 2, "prod_id": 2, "qty": 1},
            {"menu_id": 2, "prod_id": 3, "qty": 1},
        ]
        # 2x prod1, 2x prod2, 1x prod3 -> 1 Full (4.00) + 1 Small (1.50)
        res = compute_phantom_menus({1: 2, 2: 2, 3: 1}, menus, rules)
        self.assertEqual(res, {1: 1, 2: 1})

    def test_voucher_usage_constraints_product_menu_category_custom(self):
        """Verify Use Voucher constraints across all 4 voucher types. In: none. Out: None."""
        vouchers = {
            1: {"voucher_id": 1, "voucher_name": "ProdV", "voucher_type": "product", "prod_id": 1},
            2: {"voucher_id": 2, "voucher_name": "MenuV", "voucher_type": "menu", "menu_id": 1},
            3: {"voucher_id": 3, "voucher_name": "CatV", "voucher_type": "category", "category_id": 10},
            4: {"voucher_id": 4, "voucher_name": "CustomV", "voucher_type": "custom"},
        }
        prod_cats = {1: 10, 2: 10, 3: 20}

        # Valid case
        errs = validate_voucher_usage(
            voucher_used_qtys={1: 1, 2: 1, 3: 3, 4: 5},
            product_qtys={1: 1, 2: 2},
            menu_qtys={1: 1},
            vouchers_by_id=vouchers,
            product_categories=prod_cats,
        )
        self.assertEqual(errs, [])

        # Exceeding product, menu and category limits
        errs_bad = validate_voucher_usage(
            voucher_used_qtys={1: 2, 2: 2, 3: 4},
            product_qtys={1: 1, 2: 2},
            menu_qtys={1: 1},
            vouchers_by_id=vouchers,
            product_categories=prod_cats,
        )
        self.assertEqual(len(errs_bad), 3)

    def test_voucher_expiration_filter(self):
        """Verify expired or inactive vouchers are excluded on ref_date. In: none. Out: None."""
        self.assertTrue(is_voucher_valid_on_date({"is_active": True, "expiration_date": date(2027, 1, 1)}, date(2026, 8, 20)))
        self.assertFalse(is_voucher_valid_on_date({"is_active": True, "expiration_date": date(2026, 8, 19)}, date(2026, 8, 20)))
        self.assertFalse(is_voucher_valid_on_date({"is_active": False, "expiration_date": None}, date(2026, 8, 20)))

    def test_invoice_totals_normal_clamped_and_complimentary(self):
        """Verify base_price (products + buy voucher), clamping at 0, and order_as_voucher zeroing. In: none. Out: None."""
        # Normal with buy voucher + menu + use voucher + special discount
        t1 = compute_invoice_totals(
            product_qtys={1: 2},
            product_prices={1: 7.50},
            menu_qtys={1: 1},
            menu_discounts={1: 1.50},
            voucher_used_qtys={1: 1},
            voucher_values={1: 5.00},
            voucher_sold_qtys={1: 1},
            voucher_prices={1: 5.00},
            special_discount=1.00,
            order_as_voucher=False,
        )
        self.assertEqual(t1["n_products"], 2)
        self.assertEqual(t1["base_price"], 20.00)  # 15.00 + 5.00 buy voucher
        self.assertEqual(t1["total_discounts"], 7.50)  # 1.50 + 5.00 + 1.00
        self.assertEqual(t1["final_price"], 12.50)

        # Clamped at 0.00 if discounts > base_price
        t2 = compute_invoice_totals(
            product_qtys={1: 1},
            product_prices={1: 3.00},
            menu_qtys={},
            menu_discounts={},
            voucher_used_qtys={1: 1},
            voucher_values={1: 10.00},
            voucher_sold_qtys={},
            voucher_prices={},
        )
        self.assertEqual(t2["final_price"], 0.00)

        # Staff / complimentary order_as_voucher = True
        t3 = compute_invoice_totals(
            product_qtys={1: 3},
            product_prices={1: 7.50},
            menu_qtys={},
            menu_discounts={},
            voucher_used_qtys={},
            voucher_values={},
            voucher_sold_qtys={},
            voucher_prices={},
            order_as_voucher=True,
        )
        self.assertEqual(t3["base_price"], 22.50)
        self.assertEqual(t3["total_discounts"], 22.50)
        self.assertEqual(t3["final_price"], 0.00)

    def test_historical_prices_preserved_on_update(self):
        """Verify resolve_update_prices keeps historical unit_price for existing lines and uses new price for new products. In: none. Out: None."""
        existing = [{"prod_id": 1, "unit_price": 7.50}]
        current = {1: 9.00, 2: 4.50}
        resolved = resolve_update_prices(existing, current)
        self.assertEqual(resolved[1], 7.50)
        self.assertEqual(resolved[2], 4.50)

    def test_recipe_cost_with_uom_conversion(self):
        """Verify compute_recipe_cost converts kg/g via uom_conversions on demo project. In: none. Out: None."""
        with tempfile.TemporaryDirectory() as tmp:
            proj = create_project(Path(tmp), "DemoCost", demo=True)
            dc = Datacenter(proj)
            # Recipe 1 (Margherita): 250g*0.01 + 80g*0.006 + 100g*0.015 = 2.50 + 0.48 + 1.50 = 4.48
            cost = compute_recipe_cost(
                1,
                dc.database["ingredients_recipes"],
                dc.database["ingredients"],
                dc.database["uom_conversions"],
            )
            self.assertEqual(cost, 4.48)

            # Replace Margherita dough line using kg instead of g (0.25 kg == 250 g) -> same cost 4.48
            dc.replace_child_rows(
                "ingredients_recipes",
                "recipe_id",
                1,
                [
                    {"ing_id": 1, "ing_qty": 0.25, "ing_uom": "kg"},
                    {"ing_id": 2, "ing_qty": 80.0, "ing_uom": "g"},
                    {"ing_id": 3, "ing_qty": 100.0, "ing_uom": "g"},
                ],
            )
            cost_kg = compute_recipe_cost(
                1,
                dc.database["ingredients_recipes"],
                dc.database["ingredients"],
                dc.database["uom_conversions"],
            )
            self.assertEqual(cost_kg, 4.48)


if __name__ == "__main__":
    unittest.main()
