from __future__ import annotations

from datetime import datetime
from pathlib import Path

import customtkinter as ctk
import polars as pl

from ctk_spinbox import CTkSpinbox


class cassa(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master)

        self.project_root = Path(__file__).resolve().parents[3]
        self.products_path = self.project_root / "products.csv"
        self.categories_path = self.project_root / "categories.csv"
        self.invoices_path = self.project_root / "invoices.csv"
        self.orders_path = self.project_root / "products_orders.csv"

        self.invoice_schema = {
            "invoice_id": pl.Int64,
            "price": pl.Float64,
            "notes": pl.Utf8,
            "customer_id": pl.Int64,
            "customer_name": pl.Utf8,
            "timestamp": pl.Utf8,
        }
        self.order_schema = {
            "invoice_id": pl.Int64,
            "product": pl.Utf8,
            "quantity": pl.Int64,
        }

        self.category_colors = self._load_category_colors()
        self.products = self._load_products()
        self.selected_quantities: dict[str, int] = {}
        self.next_customer_id = self._compute_next_customer_id()

        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)
        self.grid_columnconfigure(0, weight=2)
        self.grid_columnconfigure(1, weight=1)

        self.left_scroll = ctk.CTkScrollableFrame(self)
        self.left_scroll.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=(8, 4))
        self.left_scroll.grid_columnconfigure(0, weight=1)

        self.right_panel = ctk.CTkFrame(self)
        self.right_panel.grid(row=0, column=1, sticky="nsew", padx=(4, 8), pady=(8, 4))
        self.right_panel.grid_columnconfigure(0, weight=1)

        self.bottom_panel = ctk.CTkFrame(self)
        self.bottom_panel.grid(row=1, column=0, columnspan=2, sticky="ew", padx=8, pady=(4, 8))
        self.bottom_panel.grid_columnconfigure((0, 1), weight=1)

        self._build_left_panel()
        self._build_right_panel()
        self._build_bottom_panel()
        self._populate_product_buttons()
        self._refresh_selected_products()
        self._update_total_display()

    def _build_left_panel(self):
        self.available_section = ctk.CTkFrame(self.left_scroll)
        self.available_section.grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 12))
        self.available_section.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self.available_section, text="Available products", anchor="w").grid(
            row=0, column=0, sticky="ew", padx=8, pady=(8, 6)
        )

        self.products_buttons_frame = ctk.CTkFrame(self.available_section)
        self.products_buttons_frame.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 8))
        for column in range(3):
            self.products_buttons_frame.grid_columnconfigure(column, weight=1)

        self.selected_section = ctk.CTkFrame(self.left_scroll)
        self.selected_section.grid(row=1, column=0, sticky="ew", padx=6, pady=(0, 6))
        self.selected_section.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self.selected_section, text="Selected products", anchor="w").grid(
            row=0, column=0, sticky="ew", padx=8, pady=(8, 6)
        )

        self.selected_products_frame = ctk.CTkFrame(self.selected_section)
        self.selected_products_frame.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 8))
        self.selected_products_frame.grid_columnconfigure(0, weight=1)

        self.selected_placeholder = ctk.CTkLabel(
            self.selected_products_frame,
            text="No products selected",
            anchor="w",
        )
        self.selected_placeholder.grid(row=0, column=0, sticky="ew", padx=8, pady=8)

    def _build_right_panel(self):
        self.right_panel.grid_rowconfigure(9, weight=1)

        ctk.CTkLabel(self.right_panel, text="Customer ID").grid(row=0, column=0, sticky="w", padx=12, pady=(12, 4))
        self.customer_id_value = ctk.StringVar(value=str(self.next_customer_id))
        self.customer_id_label = ctk.CTkLabel(self.right_panel, textvariable=self.customer_id_value, anchor="w")
        self.customer_id_label.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 10))

        ctk.CTkLabel(self.right_panel, text="Customer name").grid(row=2, column=0, sticky="w", padx=12, pady=(0, 4))
        self.customer_name_entry = ctk.CTkEntry(self.right_panel, placeholder_text="Customer name")
        self.customer_name_entry.grid(row=3, column=0, sticky="ew", padx=12, pady=(0, 10))

        ctk.CTkLabel(self.right_panel, text="Price").grid(row=4, column=0, sticky="w", padx=12, pady=(0, 4))
        self.price_value = ctk.StringVar(value="0.00 €")
        self.price_label = ctk.CTkLabel(self.right_panel, textvariable=self.price_value, anchor="w")
        self.price_label.grid(row=5, column=0, sticky="ew", padx=12, pady=(0, 10))

        ctk.CTkLabel(self.right_panel, text="Discount").grid(row=6, column=0, sticky="w", padx=12, pady=(0, 4))
        self.discount_spinbox = CTkSpinbox(
            self.right_panel,
            text="Discount",
            sep=": ",
            value=0,
            min_value=0,
            max_value=100000,
            step_value=0.5,
        )
        self.discount_spinbox.grid(row=7, column=0, sticky="w", padx=12, pady=(0, 10))

        original_add = self.discount_spinbox.add

        def _add_and_refresh(delta, original_add=original_add):
            original_add(delta)
            self._update_total_display()

        self.discount_spinbox.add = _add_and_refresh
        self.discount_spinbox.entry.bind("<KeyRelease>", self._on_discount_change)
        self.discount_spinbox.entry.bind("<FocusOut>", self._on_discount_change)
        self.discount_spinbox.entry.bind("<Return>", self._on_discount_change)

        ctk.CTkLabel(self.right_panel, text="Notes").grid(row=8, column=0, sticky="w", padx=12, pady=(0, 4))
        self.notes_text = ctk.CTkTextbox(self.right_panel, height=160, wrap="word")
        self.notes_text.grid(row=9, column=0, sticky="nsew", padx=12, pady=(0, 12))

    def _build_bottom_panel(self):
        self.clear_button = ctk.CTkButton(self.bottom_panel, text="Clear data", command=self.cancel_order)
        self.clear_button.grid(row=0, column=0, sticky="ew", padx=(8, 4), pady=8)

        self.confirm_button = ctk.CTkButton(self.bottom_panel, text="Confirm order", command=self.confirm_order)
        self.confirm_button.grid(row=0, column=1, sticky="ew", padx=(4, 8), pady=8)

    def _populate_product_buttons(self):
        for widget in self.products_buttons_frame.winfo_children():
            widget.destroy()

        if not self.products:
            ctk.CTkLabel(self.products_buttons_frame, text="No active products found").grid(
                row=0, column=0, sticky="ew", padx=8, pady=8
            )
            return

        for index, product in enumerate(self.products):
            row = index // 3
            column = index % 3
            button = ctk.CTkButton(
                self.products_buttons_frame,
                text=product["name"],
                fg_color=product["color"],
                hover_color=self._shift_color(product["color"], -20),
                text_color=self._contrast_text_color(product["color"]),
                command=lambda name=product["name"]: self._add_product(name),
            )
            button.grid(row=row, column=column, sticky="ew", padx=4, pady=4)

    def _refresh_selected_products(self):
        for widget in self.selected_products_frame.winfo_children():
            widget.destroy()

        if not self.selected_quantities:
            self.selected_placeholder = ctk.CTkLabel(
                self.selected_products_frame,
                text="No products selected",
                anchor="w",
            )
            self.selected_placeholder.grid(row=0, column=0, sticky="ew", padx=8, pady=8)
            return

        self.selected_products_frame.grid_columnconfigure(0, weight=1)
        for row_index, product_name in enumerate(sorted(self.selected_quantities.keys())):
            row_frame = ctk.CTkFrame(self.selected_products_frame)
            row_frame.grid(row=row_index, column=0, sticky="ew", padx=4, pady=4)
            row_frame.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(row_frame, text=product_name, anchor="w").grid(
                row=0, column=0, sticky="ew", padx=(8, 6), pady=8
            )
            ctk.CTkLabel(row_frame, text=str(self.selected_quantities[product_name]), width=50).grid(
                row=0, column=1, sticky="e", padx=(0, 6), pady=8
            )
            ctk.CTkButton(
                row_frame,
                text="x",
                width=30,
                fg_color="#D32F2F",
                hover_color="#B71C1C",
                command=lambda name=product_name: self._remove_product(name),
            ).grid(row=0, column=2, sticky="e", padx=(0, 8), pady=8)

    def _add_product(self, product_name):
        self.selected_quantities[product_name] = self.selected_quantities.get(product_name, 0) + 1
        self._refresh_selected_products()
        self._update_total_display()

    def _remove_product(self, product_name):
        if product_name in self.selected_quantities:
            del self.selected_quantities[product_name]
            self._refresh_selected_products()
            self._update_total_display()

    def _on_discount_change(self, event=None):
        self._update_total_display()

    def _update_total_display(self):
        base_price = self._compute_base_price()
        discount = self._get_discount_value()
        total_price = max(0.0, base_price - discount)
        self.price_value.set(f"{total_price:.2f} €")
        return total_price

    def _compute_base_price(self):
        product_map = {product["name"]: product for product in self.products}
        total = 0.0
        for product_name, quantity in self.selected_quantities.items():
            product = product_map.get(product_name)
            if product is None:
                continue
            total += float(product["price"]) * int(quantity)
        return total

    def _get_discount_value(self):
        try:
            return float(self.discount_spinbox.get())
        except Exception:
            return 0.0

    def _get_notes(self):
        return self.notes_text.get("1.0", "end").strip()

    def cancel_order(self):
        self.selected_quantities.clear()
        self.customer_name_entry.delete(0, "end")
        self.discount_spinbox.count = 0
        self.discount_spinbox.set_entry()
        self.notes_text.delete("1.0", "end")
        self._refresh_selected_products()
        self._update_total_display()

    def confirm_order(self):
        if not self.selected_quantities:
            return

        invoice_id = self._compute_next_invoice_id()
        customer_id = int(self.customer_id_value.get())
        customer_name = self.customer_name_entry.get().strip()
        notes = self._get_notes()
        timestamp = datetime.now().isoformat(timespec="seconds")
        total_price = self._update_total_display()

        invoice_row = {
            "invoice_id": int(invoice_id),
            "price": float(total_price),
            "notes": notes,
            "customer_id": int(customer_id),
            "customer_name": customer_name,
            "timestamp": timestamp,
        }

        order_rows = []
        for product_name, quantity in self.selected_quantities.items():
            order_rows.append(
                {
                    "invoice_id": int(invoice_id),
                    "product": product_name,
                    "quantity": int(quantity),
                }
            )

        self._append_rows(self.invoices_path, [invoice_row], self.invoice_schema)
        self._append_rows(self.orders_path, order_rows, self.order_schema)

        self.next_customer_id = invoice_id + 1
        self.customer_id_value.set(str(self.next_customer_id))
        self.selected_quantities.clear()
        self.customer_name_entry.delete(0, "end")
        self.discount_spinbox.count = 0
        self.discount_spinbox.set_entry()
        self.notes_text.delete("1.0", "end")
        self._refresh_selected_products()
        self._update_total_display()

    def _load_products(self):
        path = self.products_path
        if not path.exists() or path.stat().st_size == 0:
            return []

        table = pl.read_csv(path, separator=";")
        products = []
        for row in table.to_dicts():
            if not self._is_active_product(row):
                continue
            name = str(row.get("name", "")).strip()
            if not name:
                continue
            category = str(row.get("category", "")).strip()
            price = self._to_float(row.get("price", 0))
            products.append(
                {
                    "name": name,
                    "category": category,
                    "price": price,
                    "color": self.category_colors.get(category, "#3B8ED0"),
                }
            )

        products.sort(key=lambda item: (item["category"], item["name"]))
        return products

    def _load_category_colors(self):
        path = self.categories_path
        if not path.exists() or path.stat().st_size == 0:
            return {}

        table = pl.read_csv(path, separator=";")
        colors = {}
        for row in table.to_dicts():
            catname = str(row.get("catname", "")).strip()
            color = str(row.get("color", "")).strip() or "#3B8ED0"
            if catname:
                colors[catname] = color
        return colors

    def _is_active_product(self, row):
        value = row.get("is_active", True)
        if isinstance(value, bool):
            return value
        if value is None:
            return False
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "y", "on"}
        return False

    def _compute_next_invoice_id(self):
        table = self._read_table(self.invoices_path, self.invoice_schema)
        if table.is_empty():
            return 1
        try:
            max_id = table.select(pl.col("invoice_id").cast(pl.Int64, strict=False).max()).item()
        except Exception:
            max_id = None
        if max_id is None:
            return 1
        return int(max_id) + 1

    def _compute_next_customer_id(self):
        table = self._read_table(self.invoices_path, self.invoice_schema)
        if table.is_empty():
            return 1
        try:
            max_id = table.select(pl.col("customer_id").cast(pl.Int64, strict=False).max()).item()
        except Exception:
            max_id = None
        if max_id is None:
            return 1
        return int(max_id) + 1

    def _read_table(self, path, schema):
        if not path.exists() or path.stat().st_size == 0:
            return pl.DataFrame(schema=schema)

        table = pl.read_csv(path, separator=";")
        return self._normalize_table(table, schema)

    def _normalize_table(self, table, schema):
        if table is None:
            return pl.DataFrame(schema=schema)

        normalized = table
        for column, dtype in schema.items():
            if column not in normalized.columns:
                normalized = normalized.with_columns(pl.lit(None, dtype=dtype).alias(column))
        normalized = normalized.select(list(schema.keys()))
        for column, dtype in schema.items():
            normalized = normalized.with_columns(pl.col(column).cast(dtype, strict=False))
        return normalized

    def _append_rows(self, path, rows, schema):
        if not rows:
            return

        path.parent.mkdir(parents=True, exist_ok=True)
        current = self._read_table(path, schema)
        new_rows = pl.DataFrame(rows)
        new_rows = self._normalize_table(new_rows, schema)
        combined = pl.concat([current, new_rows], how="vertical_relaxed")
        combined = combined.select(list(schema.keys()))
        combined.write_csv(path, separator=";")

    def _to_float(self, value):
        try:
            return float(value)
        except Exception:
            return 0.0

    def _contrast_text_color(self, hex_color):
        hex_color = (hex_color or "#3B8ED0").lstrip("#")
        if len(hex_color) != 6:
            return "#FFFFFF"
        red = int(hex_color[0:2], 16)
        green = int(hex_color[2:4], 16)
        blue = int(hex_color[4:6], 16)
        brightness = (red * 299 + green * 587 + blue * 114) / 1000
        return "#000000" if brightness > 160 else "#FFFFFF"

    def _shift_color(self, hex_color, amount):
        hex_color = (hex_color or "#3B8ED0").lstrip("#")
        if len(hex_color) != 6:
            return "#3B8ED0"
        red = max(0, min(255, int(hex_color[0:2], 16) + amount))
        green = max(0, min(255, int(hex_color[2:4], 16) + amount))
        blue = max(0, min(255, int(hex_color[4:6], 16) + amount))
        return f"#{red:02x}{green:02x}{blue:02x}"
