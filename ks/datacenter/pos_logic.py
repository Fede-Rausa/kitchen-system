"""Pure business logic for Invoice Register (POS) and recipe cost computation."""

from datetime import date
import polars as pl
from ks.datacenter.uom import convert_uom


def compute_phantom_menus(
    product_qtys: dict[int, int],
    active_menus: list[dict],
    menu_rules: list[dict],
) -> dict[int, int]:
    """Compute applicable menu counts via deterministic phantom-order greedy algorithm. In: product_qtys (dict[int,int]), active_menus (list[dict]), menu_rules (list[dict]). Out: dict[int,int] mapping menu_id -> count."""
    rules_by_menu: dict[int, list[tuple[int, int]]] = {}
    for rule in menu_rules:
        mid = int(rule["menu_id"])
        rules_by_menu.setdefault(mid, []).append((int(rule["prod_id"]), int(rule["qty"])))

    candidates = []
    for menu in active_menus:
        mid = int(menu["menu_id"])
        reqs = rules_by_menu.get(mid, [])
        if reqs:
            total_req_qty = sum(q for _pid, q in reqs)
            candidates.append((float(menu["discount_amount"]), total_req_qty, -mid, mid, reqs))

    # Deterministic priority: highest discount_amount, then highest required item count, then lowest menu_id
    candidates.sort(reverse=True)

    remaining = {int(pid): int(qty) for pid, qty in product_qtys.items() if int(qty) > 0}
    result = {int(m["menu_id"]): 0 for m in active_menus}

    for _disc, _tot, _neg_mid, mid, reqs in candidates:
        while all(remaining.get(pid, 0) >= req_qty for pid, req_qty in reqs):
            for pid, req_qty in reqs:
                remaining[pid] -= req_qty
            result[mid] += 1

    return result


def max_usable_voucher_qty(
    voucher: dict,
    product_qtys: dict[int, int],
    menu_qtys: dict[int, int],
    product_categories: dict[int, int],
) -> int | None:
    """Return max redeemable quantity for a voucher (None means unlimited). In: voucher (dict), product_qtys (dict), menu_qtys (dict), product_categories (dict[prod_id, cat_id]). Out: int or None."""
    vtype = str(voucher.get("voucher_type", "custom")).lower()
    if vtype == "product":
        pid = voucher.get("prod_id")
        return int(product_qtys.get(int(pid), 0)) if pid is not None else 0
    if vtype == "menu":
        mid = voucher.get("menu_id")
        return int(menu_qtys.get(int(mid), 0)) if mid is not None else 0
    if vtype == "category":
        cid = voucher.get("category_id")
        if cid is None:
            return 0
        cid_int = int(cid)
        return sum(int(q) for pid, q in product_qtys.items() if product_categories.get(int(pid)) == cid_int and int(q) > 0)
    return None


def validate_voucher_usage(
    voucher_used_qtys: dict[int, int],
    product_qtys: dict[int, int],
    menu_qtys: dict[int, int],
    vouchers_by_id: dict[int, dict],
    product_categories: dict[int, int],
) -> list[str]:
    """Validate selected redeemed voucher quantities against order constraints. In: voucher_used_qtys (dict), product_qtys (dict), menu_qtys (dict), vouchers_by_id (dict), product_categories (dict). Out: list[str] of error messages (empty if valid)."""
    errors: list[str] = []
    for vid, qty in voucher_used_qtys.items():
        if int(qty) <= 0:
            continue
        voucher = vouchers_by_id.get(int(vid))
        if not voucher:
            errors.append(f"Unknown voucher id {vid}")
            continue
        limit = max_usable_voucher_qty(voucher, product_qtys, menu_qtys, product_categories)
        if limit is not None and int(qty) > limit:
            errors.append(f"Voucher '{voucher['voucher_name']}': max usable is {limit}, requested {qty}")
    return errors


def is_voucher_valid_on_date(voucher: dict, ref_date: date) -> bool:
    """Check whether a voucher is active and not expired on ref_date. In: voucher (dict), ref_date (date). Out: bool."""
    if not voucher.get("is_active", True):
        return False
    exp = voucher.get("expiration_date")
    if exp is None or exp == "":
        return True
    exp_date = exp if isinstance(exp, date) else date.fromisoformat(str(exp))
    return exp_date >= ref_date


def resolve_update_prices(
    existing_order_rows: list[dict],
    current_products: dict[int, float],
) -> dict[int, float]:
    """Build unit price map for update mode: preserve historical prices for existing products, use current list price for new ones. In: existing_order_rows (list[dict]), current_products (dict[prod_id, price]). Out: dict[prod_id, float]."""
    prices = {int(pid): float(price) for pid, price in current_products.items()}
    for row in existing_order_rows:
        prices[int(row["prod_id"])] = float(row["unit_price"])
    return prices


def compute_invoice_totals(
    product_qtys: dict[int, int],
    product_prices: dict[int, float],
    menu_qtys: dict[int, int],
    menu_discounts: dict[int, float],
    voucher_used_qtys: dict[int, int],
    voucher_values: dict[int, float],
    voucher_sold_qtys: dict[int, int],
    voucher_prices: dict[int, float],
    special_discount: float = 0.0,
    order_as_voucher: bool = False,
) -> dict[str, float | int]:
    """Compute n_products, base_price, total_discounts and final_price following Module 5 invariants. In: quantity/price dicts, special_discount (float), order_as_voucher (bool). Out: totals dict."""
    n_products = sum(int(q) for q in product_qtys.values() if int(q) > 0)
    prod_base = sum(int(q) * float(product_prices.get(int(pid), 0.0)) for pid, q in product_qtys.items() if int(q) > 0)
    v_sold_base = sum(int(q) * float(voucher_prices.get(int(vid), 0.0)) for vid, q in voucher_sold_qtys.items() if int(q) > 0)
    base_price = round(prod_base + v_sold_base, 2)

    menu_disc = sum(int(q) * float(menu_discounts.get(int(mid), 0.0)) for mid, q in menu_qtys.items() if int(q) > 0)
    v_used_disc = sum(int(q) * float(voucher_values.get(int(vid), 0.0)) for vid, q in voucher_used_qtys.items() if int(q) > 0)
    spec = max(0.0, float(special_discount or 0.0))

    if order_as_voucher:
        total_discounts = base_price
        final_price = 0.0
    else:
        total_discounts = round(menu_disc + v_used_disc + spec, 2)
        final_price = max(0.0, round(base_price - total_discounts, 2))

    return {
        "n_products": n_products,
        "base_price": base_price,
        "menu_discounts": round(menu_disc, 2),
        "voucher_discounts": round(v_used_disc, 2),
        "total_discounts": total_discounts,
        "final_price": final_price,
    }


def compute_recipe_cost(
    recipe_id: int,
    ingredients_recipes_df: pl.DataFrame,
    ingredients_df: pl.DataFrame,
    uom_df: pl.DataFrame | None = None,
) -> float:
    """Compute total ingredient cost for a recipe using uom_conversions. In: recipe_id (int), ingredients_recipes_df, ingredients_df, uom_df (pl.DataFrame). Out: rounded cost (float)."""
    lines = ingredients_recipes_df.filter(pl.col("recipe_id") == int(recipe_id))
    if lines.is_empty():
        return 0.0
    ing_map = {int(r["ing_id"]): r for r in ingredients_df.to_dicts()}
    total = 0.0
    for line in lines.to_dicts():
        ing = ing_map.get(int(line["ing_id"]))
        if not ing:
            continue
        unit_price = ing.get("unit_price")
        if unit_price is None and ing.get("package_price") and ing.get("package_units"):
            unit_price = float(ing["package_price"]) / float(ing["package_units"])
        if unit_price is None:
            continue
        line_uom = line.get("ing_uom") or ing["uom"]
        qty_in_ing_uom = convert_uom(float(line["ing_qty"]), line_uom, ing["uom"], uom_df)
        total += qty_in_ing_uom * float(unit_price)
    return round(total, 2)
