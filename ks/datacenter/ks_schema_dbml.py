"""Core database schema (DBML) embedded as text: the packaged app needs no external files."""

# Verbatim copy of docs/ks_schema.dbml. Keep both in sync; tests/test_phase1.py checks it.
KS_SCHEMA_DBML = """// Kitchen System - Core Database Schema (v2)
// Storage: CSV files in projects/<project_name>/csv/ managed via Polars (datacenter)
// Machine-readable schema: docs/schema.json (generated via: python -m ks.datacenter.dbml_to_schema)
// Monetary values: Float64 rounded to 2 decimals on write.
// Soft-delete: dimension tables use is_active = false instead of physical deletion.
// QA process: schema/data changes follow the permanent QA gate in .agents/rules/kitchen-qa.md (test DBs must be isolated in throwaway folders).


// ==========================================================
// ENUMS (Single Source of Truth for UI dropdowns & validation)
// ==========================================================

Enum payment_method {
  cash          [note: 'IT: Contanti | EN: Cash']
  card          [note: 'IT: Carta | EN: Card']
  voucher       [note: 'IT: Voucher | EN: Voucher']
  complimentary [note: 'IT: Omaggio | EN: Complimentary']
}


// ==========================================================
// FACT TABLES FOR INVOICES
// ==========================================================

Table orders_products {
  order_product_id int [pk]
  invoice_id int [not null]
  prod_id int [not null]
  qty int [not null]
  unit_price float [not null, note: 'Snapshot of products.prod_price at sale time; never modified retroactively']
}

Table orders_menu_used {
  order_menu_id int [pk]
  invoice_id int [not null]
  menu_id int [not null]
  qty int [not null]
  unit_discount float [not null, note: 'Snapshot of menu_discounts.discount_amount at sale time']
}

Table orders_voucher_used {
  order_voucher_id int [pk]
  invoice_id int [not null]
  voucher_id int [not null]
  qty int [not null]
  voucher_value float [not null, note: 'Snapshot of voucher_types.value at redemption time']
}

Table orders_voucher_sold {
  voucher_sold_id int [pk]
  voucher_id int [not null]
  invoice_id int [not null]
  qty int [not null]
  unit_price float [not null, note: 'Snapshot of voucher_types.price at sale time']
}

Table invoices {
  invoice_id int [pk]

  // Columns computed automatically by the app
  base_price float [not null, note: 'sum(orders_products.qty * unit_price) + sum(orders_voucher_sold.qty * unit_price)']
  total_discounts float [not null, note: 'If order_as_voucher=true then base_price; else menu + special_discount + voucher_used']
  final_price float [not null, note: 'If order_as_voucher=true then 0.00; else max(0.0, base_price - total_discounts)']
  ts_date date [not null, note: 'ISO YYYY-MM-DD (editable in UI, defaults to today)']
  ts_time time [not null, note: 'ISO HH:MM:SS']
  order_as_voucher bool [not null, default: false, note: 'True for staff/complimentary orders (final_price = 0.00, order lines preserved)']

  // Columns added manually by the user
  customer_name text
  payment_method payment_method [not null, default: 'cash', note: 'Predefined enum: cash, card, voucher, complimentary']
  table_id text [note: 'Optional table identifier: quick presets 01..50 or free text (e.g. Bancone, Asporto)']
  notes text
  special_discount float [not null, default: 0.0]
}

Ref: orders_products.invoice_id > invoices.invoice_id
Ref: orders_products.prod_id > products.prod_id
Ref: orders_menu_used.invoice_id > invoices.invoice_id
Ref: orders_menu_used.menu_id > menu_discounts.menu_id
Ref: orders_voucher_used.invoice_id > invoices.invoice_id
Ref: orders_voucher_used.voucher_id > voucher_types.voucher_id
Ref: orders_voucher_sold.invoice_id > invoices.invoice_id
Ref: orders_voucher_sold.voucher_id > voucher_types.voucher_id


// ==========================================================
// DIMENSIONAL TABLES FOR INVOICES (Modulo 4a)
// ==========================================================

Table products {
  prod_id int [pk]
  prod_name text [not null]
  prod_price float [not null]
  category_id int [not null]
  is_active bool [not null, default: true]
}

Table categories {
  cat_id int [pk]
  cat_name text [not null]
  color text
  is_active bool [not null, default: true]
}

Table menu_discounts {
  menu_id int [pk]
  menu_name text [not null]
  discount_amount float [not null, note: 'Sole source of truth; base_price and final_price are computed on the fly from menu_rules + products.prod_price']
  is_active bool [not null, default: true]
}

Table menu_rules {
  rule_id int [pk]
  menu_id int [not null]
  prod_id int [not null]
  qty int [not null]

  indexes {
    (menu_id, prod_id) [unique]
  }
}

Table voucher_types {
  voucher_id int [pk]
  voucher_name text [not null]
  voucher_type text [not null, note: 'One of: category, product, menu, custom']
  menu_id int [note: 'Non-null only if voucher_type = menu']
  prod_id int [note: 'Non-null only if voucher_type = product']
  category_id int [note: 'Non-null only if voucher_type = category']
  price float [not null, note: 'Amount paid to buy the voucher (adds to base_price)']
  value float [not null, note: 'Discount value when redeeming the voucher (adds to total_discounts); typically >= price']
  expiration_date date
  description text
  is_active bool [not null, default: true]
  printer_template text [not null, note: 'Template filename inside json/voucher_templates/']
}

Ref: products.category_id > categories.cat_id
Ref: menu_rules.menu_id > menu_discounts.menu_id
Ref: menu_rules.prod_id > products.prod_id
Ref: voucher_types.menu_id > menu_discounts.menu_id
Ref: voucher_types.prod_id > products.prod_id
Ref: voucher_types.category_id > categories.cat_id


// ==========================================================
// DIMENSIONAL TABLES FOR FOOD MANAGEMENT (Modulo 4b)
// ==========================================================

Table ingredients {
  ing_id int [pk]
  ing_name text [not null]
  uom text [not null, note: 'Canonical unit of measure for this ingredient (g, kg, ml, cl, L, pz...)']
  unit_price float [note: 'Derived as package_price / package_units when package fields are set']
  package_price float
  package_units float
  is_active bool [not null, default: true]
}

Table recipes {
  recipe_id int [pk]
  prod_id int [not null, unique, note: '1-to-1: at most one recipe per product']
  prod_qty int [not null, default: 1]
  is_active bool [not null, default: true]
}

Table ingredients_recipes {
  rule_id int [pk]
  recipe_id int [not null]
  ing_id int [not null]
  ing_qty float [not null]
  ing_uom text [note: 'Unit of measure; converted to ingredients.uom via uom_conversions']

  indexes {
    (recipe_id, ing_id) [unique]
  }
}

Ref: recipes.prod_id - products.prod_id
Ref: ingredients_recipes.recipe_id > recipes.recipe_id
Ref: ingredients_recipes.ing_id > ingredients.ing_id


// ==========================================================
// DIMENSIONAL TABLES FOR COST MANAGEMENT (Modulo 4b)
// ==========================================================

Table expenses {
  expense_id int [pk]
  expense_date date [not null]
  expense_amount float [not null]
  owner text
  description text
}

Table ingredients_inventory {
  item_id int [pk]
  expense_id int [note: 'Nullable: linked to expenses for purchases; null for stock counts/adjustments']
  ing_id int [not null]
  ing_qty float [not null]
  ing_uom text [note: 'Unit of measure; converted to ingredients.uom via uom_conversions']
  measurement_record_date date [not null]
  measurement_record_time time
  is_active bool [not null, default: true]
}

Ref: ingredients_inventory.expense_id > expenses.expense_id
Ref: ingredients_inventory.ing_id > ingredients.ing_id


// ==========================================================
// REFERENCE TABLE FOR UNIT OF MEASURE CONVERSIONS
// ==========================================================

Table uom_conversions {
  conv_id int [pk]
  from_uom text [not null, note: 'Source unit (e.g. g, kg, ml, cl, L)']
  to_uom text [not null, note: 'Target unit (e.g. kg, g, L, ml, cl)']
  factor float [not null, note: 'Multiply qty by factor to convert from_uom -> to_uom']

  indexes {
    (from_uom, to_uom) [unique]
  }
}


// ==========================================================
// MERGED PROJECTS EXTENSION (Modulo 1 - Merge Projects)
// Created ONLY inside a merged project:
// - Table projects (project_id int [pk], project_name text [not null])
// - Column project_id int [not null] (FK -> projects.project_id) added to all tables above
// - All integer PKs/FKs are deterministically remapped sequentially per table in topological order
// ==========================================================
"""
