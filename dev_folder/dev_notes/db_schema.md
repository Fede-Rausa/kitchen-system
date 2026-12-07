# Kitchen System - Database schema (DRAFT v0.1)

Status: first draft for review. Nothing in the code or in `data/csv/` follows this schema yet.

## 1. Conventions

- Storage: one CSV per table in `data/csv/<table>.csv`, loaded as Polars DataFrames, queried via `pl.SQLContext`. CSV has no constraints: **the datacenter functions enforce PK, FK and not-null**.
- Types are Polars dtypes: `Int64`, `Float64`, `String`, `Boolean`, `Date`, `Datetime`.
- Table names are plural, snake_case. Ids are `<entity>_id`, `Int64`, assigned by the datacenter (`max + 1`, first id = 1). Zero padding is display only.
- Money and costs are `Float64`, rounded to 2 decimals (costs per unit may have more).
- **No physical delete** on dimension tables: set `is_active = false`. History (`orders`, `invoices`) keeps pointing to them.
- **History without versioning**: price and cost are copied into `orders` at sale time (`product_price`, `unit_cost`). Changing a product or ingredient never alters past sales.
- **Event dimension**: only `invoices` carries `event_id`. Reports filter by event with `JOIN invoices`. No `project_id` / `session_id` anywhere.
- Nullable columns are marked `null`. Everything else is not null.

## 2. Relationships

| Child column | Parent column | Meaning |
|---|---|---|
| `events.organization_id` | `organizations.organization_id` | an event is run by one organization |
| `products.category_id` | `categories.category_id` | a product belongs to one category |
| `menu_products.menu_id` | `menus.menu_id` | products composing a menu |
| `menu_products.product_id` | `products.product_id` | |
| `recipes.product_id` | `products.product_id` | ingredients of a product |
| `recipes.ingredient_id` | `ingredients.ingredient_id` | |
| `invoices.event_id` | `events.event_id` | event in which the sale happened |
| `orders.invoice_id` | `invoices.invoice_id` | order lines of an invoice |
| `orders.product_id` | `products.product_id` | sold product |
| `orders.menu_id` (null) | `menus.menu_id` | menu the line came from, if any |

```mermaid
erDiagram
    organizations ||--o{ events : runs
    events ||--o{ invoices : has
    invoices ||--|{ orders : contains
    products ||--o{ orders : sold_in
    menus ||--o{ orders : sold_as
    categories ||--o{ products : groups
    menus ||--|{ menu_products : composed_of
    products ||--o{ menu_products : in
    products ||--o{ recipes : made_with
    ingredients ||--o{ recipes : used_in
```

## 3. Tables

### organizations
Who runs events (association, restaurant, festival committee). Lets the same data serve more organizations.
PK: `organization_id`

| Column | Type | Notes |
|---|---|---|
| organization_id | Int64 | PK |
| organization_name | String | unique among active rows |
| notes | String null | |
| is_active | Boolean | |

### events
A bounded occasion with sales (a festival, a weekend, a service). The context filter for all reports.
PK: `event_id` | FK: `organization_id`

| Column | Type | Notes |
|---|---|---|
| event_id | Int64 | PK |
| event_name | String | |
| organization_id | Int64 | FK -> organizations |
| start_date | Date | |
| end_date | Date null | null = open or single day |
| notes | String null | |
| is_active | Boolean | |

The "current event" selected in the cassa is stored in `data/json/settings.json` (`current_event_id`), not in a table.

### categories
Product groups, with the colour used by the cassa buttons.
PK: `category_id`

| Column | Type | Notes |
|---|---|---|
| category_id | Int64 | PK |
| category_name | String | |
| category_colour | String | hex, e.g. `#E74C3C` |
| is_active | Boolean | |

### products
Items on sale. Current list price lives here.
PK: `product_id` | FK: `category_id`

| Column | Type | Notes |
|---|---|---|
| product_id | Int64 | PK |
| product_name | String | |
| category_id | Int64 | FK -> categories |
| product_price | Float64 | current list price |
| description | String null | |
| is_active | Boolean | replaces current `is_enabled` |

### menus
Fixed bundles sold at a discounted price. Replaces `menu_discounts`: `base_price` and the discount are computed from `menu_products`, not stored.
PK: `menu_id`

| Column | Type | Notes |
|---|---|---|
| menu_id | Int64 | PK |
| menu_name | String | |
| final_price | Float64 | price of the bundle |
| is_active | Boolean | |

### menu_products
Content of each menu.
PK: (`menu_id`, `product_id`) | FK: `menu_id`, `product_id`

| Column | Type | Notes |
|---|---|---|
| menu_id | Int64 | PK, FK -> menus |
| product_id | Int64 | PK, FK -> products |
| qty | Int64 | units of the product in one menu |

### ingredients
Raw materials with unit cost.
PK: `ingredient_id`

| Column | Type | Notes |
|---|---|---|
| ingredient_id | Int64 | PK |
| ingredient_name | String | |
| unit_of_measure | String | `g`, `ml`, `pz` ... |
| unit_cost | Float64 | cost per one unit of measure (current) |
| unit_kcal | Float64 null | kept from current CSV |
| is_active | Boolean | |

### recipes
Quantity of each ingredient needed for one unit of a product. Used for cost and margin.
PK: (`product_id`, `ingredient_id`) | FK: both

| Column | Type | Notes |
|---|---|---|
| product_id | Int64 | PK, FK -> products |
| ingredient_id | Int64 | PK, FK -> ingredients |
| ingredient_qty | Float64 | in the ingredient's unit of measure |

### invoices
One row per sale (receipt) at the cassa.
PK: `invoice_id` | FK: `event_id`

| Column | Type | Notes |
|---|---|---|
| invoice_id | Int64 | PK |
| event_id | Int64 | FK -> events |
| customer_name | String null | |
| base_price | Float64 | sum of order lines before discounts |
| total_discounts | Float64 | |
| total_price | Float64 | `base_price - total_discounts` |
| payment_method | String | e.g. Cash, Credit Card |
| table_id | String null | physical table, from current UI |
| delivery_service | String null | e.g. Tray, Takeaway, from current UI |
| created_at | Datetime | replaces separate `date` and `time` |
| notes | String null | |

### orders
Lines of an invoice, with price and cost frozen at sale time.
PK: `order_line_id` | FK: `invoice_id`, `product_id`, `menu_id`

| Column | Type | Notes |
|---|---|---|
| order_line_id | Int64 | PK (surrogate: same product may appear twice, alone and in a menu) |
| invoice_id | Int64 | FK -> invoices |
| product_id | Int64 | FK -> products |
| menu_id | Int64 null | FK -> menus, set if the line came from a menu |
| qty | Int64 | |
| product_price | Float64 | unit price at sale time |
| unit_cost | Float64 | recipe cost of one unit at sale time |

## 4. Who writes and reads what

| Table | Written by (app part) | Read by |
|---|---|---|
| organizations | events screen (new) | events screen, reports |
| events | events screen (new); current event chosen in settings | cassa (shows event), reports |
| categories | `ks_products.py`, tab *categories* | cassa buttons colour, products tab |
| products | `ks_products.py`, tab *products* | cassa, menus, recipes |
| menus, menu_products | menus tab in `ks_products.py` (new) | cassa |
| ingredients | `ks_products.py`, tab *ingredients* | recipes |
| recipes | `ks_products.py`, tab *recipes* | cost computation at confirm, reports |
| invoices | `ks_confirm_panel.py` (confirm, update, delete) with data from `ks_invoice_panel.py` | cassa "change invoice by id", reports |
| orders | `ks_confirm_panel.py` with data from `ks_order_spinqty.py` | same as invoices |

Not in tables: notes (`ks_texteditor.py` -> `data/notes/*.txt`) and settings (`data/json/settings.json`).
Today `confirm_invoice` only prints the invoice: saving to `invoices` and `orders` is still to be implemented.

## 5. Integrity rules (enforced in `ks/datacenter`)

1. Insert: new id = `max + 1`; required FK must exist and reference an active row.
2. Never delete a row referenced by another table. Set `is_active = false`.
3. Saving an invoice writes `invoices` and all its `orders` lines together (all or nothing), copying `product_price` from `products` and computing `unit_cost` from `recipes x ingredients.unit_cost`.
4. Editing a product price or ingredient cost never touches `orders`.
5. `total_price = base_price - total_discounts`; `base_price = sum(qty * product_price)` over the invoice's lines.

## 6. Migration from current CSV (outline)

| Current | New |
|---|---|
| `products.prod_name`, `category` (text) | `product_id`, `category_id` (assigned, names resolved) |
| `products.price`, `is_enabled` | `product_price`, `is_active` |
| `categories.category`, `color` | `category_name`, `category_colour` |
| `ingredients.ing_name`, `unit_price`, `unit_measure` | `ingredient_name`, `unit_cost`, `unit_of_measure` |
| `recipes.prod_name`, `ing_name`, `qty` | `product_id`, `ingredient_id`, `ingredient_qty` |
| `orders.prod_name` | `product_id`; `product_price` taken from current price |
| `invoices.timestamp`, `base_price`, `tot_discounts`, `final_price` | `created_at`, `base_price`, `total_discounts`, `total_price` |
| (none) | one "Legacy" organization and event for all existing invoices |

## 7. Open questions for review

1. Table naming: plural everywhere (`organizations`) or singular as in your first list (`organization`)?
2. Menu sales: store one order line per product with `menu_id`, and the menu discount only in `invoices.total_discounts`? Or allocate the discount to each line?
3. Per-event prices: add `price_lists` and `price_list_items` now, or only when needed? Same question for versioned ingredient costs (`ingredient_costs`).
4. `payment_method`, `table_id`, `delivery_service`: free text from a dropdown, or small lookup tables?
5. `events.is_active`: is it needed, or is `end_date` enough?
6. Money as `Float64` (simple, rounding risk) or integer cents (exact, more conversion code)?
7. `unit_kcal`: keep in `ingredients`?
