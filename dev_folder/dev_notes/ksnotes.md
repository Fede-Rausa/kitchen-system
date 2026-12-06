## tables
for kitchen systems

main data:
- invoices (to compile) : invoice_id, session_id, customer_id, base_price, discount_id, total_discount, total_price, notes, timestamp
- products_orders(to compile) : invoice_id, order_id, notes, product, product_price, quantity
- products_prices (to compile) 

Others:
- sessions (bridge between event and invoices_fact)
- event (to compile)
- organization (to compile)
- product_ingredient (to compile)
- ingredient_prices_calories (to compile)
- order_status (to compile)
- ledger (partially auto filled)

Computed:
- product_calories (auto filled)
- sold_cost (auto filled)
- day_product_sales (auto filled)
- ingredients_shopping_list (auto filled)



## managers

- mainapp => (navbar, datacenter)
- products (subframes: categories, products)
- cassa (subframes: order, money, id)
- printer
- tables (read datacenter)
- notes
- reports


## ui

Cassa:
- buttons for products
- scrollable viewer of products in order
- widget spinbox for selected product (add 1 or -1, default 1, x button, ordergroup selectbox)
- panel for product groups
- group of products of same category
- group of buttons for discounts applications
- group of buttons to compute balance
- confirmation button, clear button
- total price label, total discount label, notes textarea, name entry, id label



## functions

