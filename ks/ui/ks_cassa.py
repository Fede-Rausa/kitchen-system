# FLOW: product/menu/voucher spinbox -> on_order_changed -> compute_phantom_menus + compute_invoice_totals -> update_summary_ui
# FLOW: confirm_button -> on_confirm_click -> validate_voucher_usage -> dc.save_invoice_atomic -> on_clear_click
# FLOW: load_invoice_button -> on_load_invoice_click -> dc.get_invoice_bundle + resolve_update_prices -> populate UI
# FLOW: delete_last_button -> on_delete_last_click -> CTkMessagebox -> dc.delete_last_invoice -> on_clear_click

from datetime import date, datetime
import math
import customtkinter as ctk
from CTkMessagebox import CTkMessagebox
from ks.ctk_items.ctk_date_picker import CTkDatePicker
from ks.ctk_items.ctk_searchbar import CTkSearchableComboBox
from ks.ctk_items.ctk_spinbox import CTkSpinbox
from ks.datacenter.pos_logic import (
    compute_invoice_totals,
    compute_phantom_menus,
    is_voucher_valid_on_date,
    max_usable_voucher_qty,
    resolve_update_prices,
    validate_voucher_usage,
)
from ks.datacenter.printer_engine import print_order_documents
from ks.datacenter.schema import PAYMENT_METHODS
from ks.i18n.translator import t

PRIMARY_GREEN = "#2E7D32"
PRIMARY_GREEN_HOVER = "#1B5E20"
DANGER_RED = "#C62828"
DANGER_RED_HOVER = "#8E0000"
TABLE_PRESETS = ["", *[str(i).zfill(2) for i in range(1, 51)], "Bancone", "Asporto"]


class CassaScreen(ctk.CTkFrame):
    """Module 5 Invoice Register screen (Products, Menus, Vouchers, Metadata & Record Type)."""

    def __init__(self, master, app):
        """Initialize the Invoice Register screen. In: master, app (App). Out: None."""
        super().__init__(master)
        self.app = app
        self.dc = app.dc
        self.currency = app.project_settings.get("currency", "€")

        self.mode = "new"
        self.editing_invoice_id: int | None = None
        self.active_prices: dict[int, float] = {}
        self.historical_menu_discounts: dict[int, float] = {}
        self.historical_voucher_values: dict[int, float] = {}
        self.historical_voucher_prices: dict[int, float] = {}
        self.extra_product_ids: set[int] = set()

        self.prod_spinboxes: dict[int, CTkSpinbox] = {}
        self.menu_spinboxes: dict[int, CTkSpinbox] = {}
        self.v_used_spinboxes: dict[int, CTkSpinbox] = {}
        self.v_sold_spinboxes: dict[int, CTkSpinbox] = {}
        self._active_tab_key = "products"
        self._last_catalog_signature: tuple | None = None
        self._catalog_rebuild_count = 0

        self.grid_columnconfigure(0, weight=7)
        self.grid_columnconfigure(1, weight=3)
        self.grid_rowconfigure(0, weight=1)

        self.build_main_canvas()
        self.build_metadata_panel()
        self.build_record_bar()
        self.build_status_bar()
        self.reload_catalog()

    def build_main_canvas(self) -> None:
        """Build left panel with tab switcher (Products, Menus, Vouchers) and 3 switchable frames. In: none. Out: None."""
        left = ctk.CTkFrame(self, corner_radius=8)
        left.grid(row=0, column=0, sticky="nsew", padx=(12, 6), pady=(10, 6))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=1)

        tab_bar = ctk.CTkFrame(left, fg_color="transparent")
        tab_bar.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 6))
        tab_bar.grid_columnconfigure(0, weight=1)

        self.tab_switcher = ctk.CTkSegmentedButton(
            tab_bar,
            values=[t("pos.tab.products"), t("pos.tab.menus"), t("pos.tab.vouchers")],
            command=self.on_tab_switch,
            height=34,
        )
        self.tab_switcher.set(t("pos.tab.products"))
        self.tab_switcher.grid(row=0, column=0, sticky="ew")

        self.tab_badge_var = ctk.StringVar(value="")
        ctk.CTkLabel(
            tab_bar,
            textvariable=self.tab_badge_var,
            font=("Segoe UI", 11, "bold"),
            text_color=("#1B5E20", "#66BB6A"),
        ).grid(row=0, column=1, padx=(8, 0))

        self.canvas_stack = ctk.CTkFrame(left, fg_color="transparent")
        self.canvas_stack.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.canvas_stack.grid_columnconfigure(0, weight=1)
        self.canvas_stack.grid_rowconfigure(0, weight=1)

        self.products_frame = ctk.CTkFrame(self.canvas_stack, fg_color="transparent")
        self.products_frame.grid_columnconfigure(0, weight=1)
        self.products_frame.grid_rowconfigure(0, weight=1)
        self.products_scroll = ctk.CTkScrollableFrame(self.products_frame, corner_radius=6)
        self.products_scroll.grid(row=0, column=0, sticky="nsew")

        self.menus_frame = ctk.CTkFrame(self.canvas_stack, fg_color="transparent")
        self.vouchers_frame = ctk.CTkFrame(self.canvas_stack, fg_color="transparent")

        # Menus panel structure
        self.menus_frame.grid_columnconfigure(0, weight=1)
        self.menus_frame.grid_rowconfigure(1, weight=1)
        self.autofill_var = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(
            self.menus_frame,
            text=t("pos.autofill_menus"),
            variable=self.autofill_var,
            command=self.on_autofill_toggle,
        ).grid(row=0, column=0, sticky="w", padx=6, pady=(4, 6))
        self.menus_scroll = ctk.CTkScrollableFrame(self.menus_frame, corner_radius=6)
        self.menus_scroll.grid(row=1, column=0, sticky="nsew")
        self.menus_scroll.grid_columnconfigure(0, weight=1)

        # Vouchers panel structure (two clearly distinct bordered cards: Use vs Buy)
        self.vouchers_frame.grid_columnconfigure(0, weight=1)
        self.vouchers_frame.grid_columnconfigure(1, weight=1)
        self.vouchers_frame.grid_rowconfigure(0, weight=1)

        use_card = ctk.CTkFrame(self.vouchers_frame, corner_radius=8, border_width=2, border_color=("gray70", "gray35"))
        use_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=2)
        use_card.grid_columnconfigure(0, weight=1)
        use_card.grid_rowconfigure(2, weight=1)

        use_hdr = ctk.CTkFrame(use_card, fg_color=("gray85", "gray22"), corner_radius=6)
        use_hdr.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
        use_hdr.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            use_hdr,
            text=t("pos.use_voucher_badge"),
            font=("Segoe UI", 11, "bold"),
            fg_color=("#E65100", "#BF360C"),
            text_color="white",
            corner_radius=4,
            padx=8,
            pady=2,
        ).grid(row=0, column=0, padx=(8, 8), pady=6)
        ctk.CTkLabel(use_hdr, text=t("pos.use_voucher"), font=("Segoe UI", 14, "bold"), anchor="w").grid(
            row=0, column=1, sticky="ew", padx=(0, 8), pady=6
        )
        ctk.CTkLabel(
            use_card,
            text=t("pos.use_voucher_hint"),
            font=("Segoe UI", 11),
            text_color=("gray35", "gray70"),
            anchor="w",
        ).grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 4))

        self.v_used_scroll = ctk.CTkScrollableFrame(use_card, corner_radius=6)
        self.v_used_scroll.grid(row=2, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.v_used_scroll.grid_columnconfigure(0, weight=1)

        buy_card = ctk.CTkFrame(self.vouchers_frame, corner_radius=8, border_width=2, border_color=("gray70", "gray35"))
        buy_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=2)
        buy_card.grid_columnconfigure(0, weight=1)
        buy_card.grid_rowconfigure(2, weight=1)

        buy_hdr = ctk.CTkFrame(buy_card, fg_color=("gray85", "gray22"), corner_radius=6)
        buy_hdr.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
        buy_hdr.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            buy_hdr,
            text=t("pos.buy_voucher_badge"),
            font=("Segoe UI", 11, "bold"),
            fg_color=("#2E7D32", "#1B5E20"),
            text_color="white",
            corner_radius=4,
            padx=8,
            pady=2,
        ).grid(row=0, column=0, padx=(8, 8), pady=6)
        ctk.CTkLabel(buy_hdr, text=t("pos.buy_voucher"), font=("Segoe UI", 14, "bold"), anchor="w").grid(
            row=0, column=1, sticky="ew", padx=(0, 8), pady=6
        )
        ctk.CTkLabel(
            buy_card,
            text=t("pos.buy_voucher_hint"),
            font=("Segoe UI", 11),
            text_color=("gray35", "gray70"),
            anchor="w",
        ).grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 4))

        self.v_sold_scroll = ctk.CTkScrollableFrame(buy_card, corner_radius=6)
        self.v_sold_scroll.grid(row=2, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.v_sold_scroll.grid_columnconfigure(0, weight=1)

        self._show_canvas_panel("products")

    def _show_canvas_panel(self, key: str) -> None:
        """Display exactly one main canvas panel using grid/grid_remove. In: key (str). Out: None."""
        self._active_tab_key = key
        panels = {
            "products": self.products_frame,
            "menus": self.menus_frame,
            "vouchers": self.vouchers_frame,
        }
        for name, frame in panels.items():
            if name == key:
                frame.grid(row=0, column=0, sticky="nsew")
            else:
                frame.grid_remove()

    def build_metadata_panel(self) -> None:
        """Build right panel with pinned summary, scrollable form inputs, and pinned Confirm/Clear buttons. In: none. Out: None."""
        right = ctk.CTkFrame(self, corner_radius=8)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 12), pady=(10, 6))
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)

        # Pinned summary card (always visible)
        summary = ctk.CTkFrame(right, corner_radius=8, fg_color=("gray88", "gray18"))
        summary.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 6))
        summary.grid_columnconfigure(1, weight=1)

        self.summary_title_var = ctk.StringVar(value="")
        ctk.CTkLabel(summary, textvariable=self.summary_title_var, font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(8, 4)
        )
        self.items_var = ctk.StringVar(value="0")
        self.subtotal_var = ctk.StringVar(value=f"{self.currency} 0.00")
        self.discounts_var = ctk.StringVar(value=f"{self.currency} 0.00")
        self.total_var = ctk.StringVar(value=f"{self.currency} 0.00")

        for idx, (lbl_key, var) in enumerate(
            [
                ("pos.items_count", self.items_var),
                ("pos.subtotal", self.subtotal_var),
                ("pos.discounts", self.discounts_var),
            ],
            start=1,
        ):
            ctk.CTkLabel(summary, text=f"{t(lbl_key)}:", font=("Segoe UI", 12)).grid(row=idx, column=0, sticky="w", padx=10, pady=2)
            val_lbl = ctk.CTkLabel(summary, textvariable=var, font=("Segoe UI", 12, "bold"))
            if lbl_key == "pos.discounts":
                val_lbl.configure(wraplength=210, justify="right")
                self.discounts_label = val_lbl
                self._default_disc_color = val_lbl.cget("text_color")
            val_lbl.grid(row=idx, column=1, sticky="e", padx=10, pady=2)

        ctk.CTkFrame(summary, height=2, fg_color=("gray75", "gray30")).grid(row=4, column=0, columnspan=2, sticky="ew", padx=10, pady=6)
        ctk.CTkLabel(summary, text=t("pos.total_due"), font=("Segoe UI", 16, "bold")).grid(row=5, column=0, sticky="w", padx=10, pady=(2, 8))
        self.total_label = ctk.CTkLabel(summary, textvariable=self.total_var, font=("Segoe UI", 19, "bold"), text_color=("#1B5E20", "#66BB6A"))
        self.total_label.grid(row=5, column=1, sticky="e", padx=10, pady=(2, 8))
        self.qty_error_var = ctk.StringVar(value="")
        self.qty_error_label = ctk.CTkLabel(
            summary,
            textvariable=self.qty_error_var,
            font=("Segoe UI", 11, "bold"),
            text_color=("#C62828", "#EF5350"),
            wraplength=300,
            justify="left",
        )
        self.qty_error_label.grid(row=6, column=0, columnspan=2, sticky="ew", padx=10, pady=(0, 8))
        self.qty_error_label.grid_remove()

        # Scrollable middle form
        form = ctk.CTkScrollableFrame(right, fg_color="transparent")
        form.grid(row=1, column=0, sticky="nsew", padx=4, pady=2)
        form.grid_columnconfigure(1, weight=1)

        r = 0
        ctk.CTkLabel(form, text=t("pos.customer")).grid(row=r, column=0, sticky="w", padx=6, pady=4)
        self.customer_entry = ctk.CTkEntry(form, placeholder_text=t("pos.customer_placeholder"))
        self.customer_entry.grid(row=r, column=1, sticky="ew", padx=6, pady=4)

        r += 1
        ctk.CTkLabel(form, text=t("pos.table")).grid(row=r, column=0, sticky="w", padx=6, pady=4)
        self.table_combo = ctk.CTkComboBox(form, values=TABLE_PRESETS)
        self.table_combo.set("")
        self.table_combo.grid(row=r, column=1, sticky="ew", padx=6, pady=4)

        r += 1
        ctk.CTkLabel(form, text=t("pos.payment")).grid(row=r, column=0, sticky="w", padx=6, pady=4)
        self._pay_label_to_key = {t(f"payment.{m}"): m for m in PAYMENT_METHODS}
        self._pay_key_to_label = {v: k for k, v in self._pay_label_to_key.items()}
        pay_labels = list(self._pay_label_to_key.keys())
        self.payment_combo = ctk.CTkComboBox(form, values=pay_labels, state="readonly")
        self.payment_combo.set(pay_labels[0])
        self.payment_combo.grid(row=r, column=1, sticky="ew", padx=6, pady=4)

        r += 1
        ctk.CTkLabel(form, text=t("pos.special_discount")).grid(row=r, column=0, sticky="w", padx=6, pady=4)
        self.special_disc_entry = ctk.CTkEntry(form)
        self.special_disc_entry.insert(0, "0.00")
        self.special_disc_entry.bind("<KeyRelease>", lambda _e: self.update_totals_ui())
        self.special_disc_entry.grid(row=r, column=1, sticky="ew", padx=6, pady=4)

        r += 1
        self.as_voucher_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            form,
            text=t("pos.order_as_voucher"),
            variable=self.as_voucher_var,
            command=self.update_totals_ui,
        ).grid(row=r, column=0, columnspan=2, sticky="w", padx=6, pady=6)

        r += 1
        ctk.CTkLabel(form, text=t("pos.date")).grid(row=r, column=0, sticky="w", padx=6, pady=4)
        self.date_picker = CTkDatePicker(form)
        self.date_picker.set_date_format("%Y-%m-%d")
        self.date_picker.date_entry.insert(0, date.today().isoformat())
        self.date_picker.grid(row=r, column=1, sticky="ew", padx=6, pady=4)

        r += 1
        ctk.CTkLabel(form, text=t("pos.notes")).grid(row=r, column=0, columnspan=2, sticky="w", padx=6, pady=(6, 2))
        r += 1
        self.notes_box = ctk.CTkTextbox(form, height=70)
        self.notes_box.grid(row=r, column=0, columnspan=2, sticky="ew", padx=6, pady=(0, 6))

        # Pinned action buttons (always visible at bottom without scrolling)
        actions = ctk.CTkFrame(right, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="ew", padx=8, pady=(4, 8))
        actions.grid_columnconfigure(0, weight=1)

        self.confirm_btn = ctk.CTkButton(
            actions,
            text=t("pos.confirm"),
            height=42,
            font=("Segoe UI", 14, "bold"),
            fg_color=PRIMARY_GREEN,
            hover_color=PRIMARY_GREEN_HOVER,
            command=self.on_confirm_click,
        )
        self.confirm_btn.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ctk.CTkButton(
            actions,
            text=t("pos.clear"),
            height=34,
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            text_color=("black", "white"),
            command=self.on_clear_click,
        ).grid(row=1, column=0, sticky="ew")

    def build_record_bar(self) -> None:
        """Build bottom record-type bar (New / Edit invoice + Delete last invoice). In: none. Out: None."""
        bar = ctk.CTkFrame(self, corner_radius=8)
        bar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=12, pady=(2, 4))
        bar.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(bar, text=f"{t('pos.mode')}:", font=("Segoe UI", 12, "bold")).grid(row=0, column=0, padx=(10, 6), pady=8)
        self._mode_label_to_key = {t("pos.mode.new"): "new", t("pos.mode.update"): "update"}
        self.mode_combo = ctk.CTkComboBox(
            bar,
            values=list(self._mode_label_to_key.keys()),
            state="readonly",
            width=160,
            command=self.on_mode_change,
        )
        self.mode_combo.set(t("pos.mode.new"))
        self.mode_combo.grid(row=0, column=1, padx=4, pady=8)

        self.update_controls = ctk.CTkFrame(bar, fg_color="transparent")
        self.update_controls.grid(row=0, column=2, sticky="w", padx=8, pady=4)
        ctk.CTkLabel(self.update_controls, text=t("pos.select_invoice")).grid(row=0, column=0, padx=(0, 6))
        self.invoice_search = CTkSearchableComboBox(self.update_controls, values=[], width=130)
        self.invoice_search.grid(row=0, column=1, padx=4)
        ctk.CTkButton(self.update_controls, text=t("pos.load_invoice"), width=90, command=self.on_load_invoice_click).grid(
            row=0, column=2, padx=(6, 4)
        )
        self.reprint_btn = ctk.CTkButton(
            self.update_controls,
            text=t("pos.reprint"),
            width=130,
            state="disabled",
            command=self.on_reprint_click,
        )
        self.reprint_btn.grid(row=0, column=3, padx=(4, 0))
        self.update_controls.grid_remove()

        ctk.CTkButton(
            bar,
            text=t("pos.delete_last"),
            height=34,
            fg_color=DANGER_RED,
            hover_color=DANGER_RED_HOVER,
            command=self.on_delete_last_click,
        ).grid(row=0, column=3, sticky="e", padx=10, pady=8)

    def build_status_bar(self) -> None:
        """Build bottom non-blocking status feedback bar. In: none. Out: None."""
        self.status_var = ctk.StringVar(value="")
        ctk.CTkLabel(
            self,
            textvariable=self.status_var,
            anchor="w",
            font=("Segoe UI", 11),
            text_color=("gray35", "gray70"),
        ).grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=(0, 8))

    def _compute_catalog_signature(self, today: date) -> tuple:
        """Build an immutable signature of the rendered catalog state to avoid redundant widget rebuilds. In: today (date). Out: tuple."""
        visible_prods = sorted(
            (
                int(p["prod_id"]),
                str(p["prod_name"]),
                round(self.active_prices.get(int(p["prod_id"]), float(p["prod_price"])), 2),
                int(p["category_id"]),
                bool(p["is_active"]),
            )
            for pid, p in self.all_products.items()
            if p["is_active"] or pid in self.extra_product_ids
        )
        cats = tuple(
            (int(c["cat_id"]), str(c["cat_name"]), str(c.get("color") or ""))
            for c in sorted(self.all_categories.values(), key=lambda x: int(x["cat_id"]))
        )
        menus = tuple(
            (
                int(m["menu_id"]),
                str(m["menu_name"]),
                round(self.historical_menu_discounts.get(int(m["menu_id"]), float(m["discount_amount"])), 2),
                round(self._menu_final_prices.get(int(m["menu_id"]), 0.0), 2),
            )
            for m in self.active_menus
        )
        vouchers = tuple(
            (
                int(v["voucher_id"]),
                str(v["voucher_name"]),
                round(self.historical_voucher_values.get(int(v["voucher_id"]), float(v["value"])), 2),
                round(self.historical_voucher_prices.get(int(v["voucher_id"]), float(v["price"])), 2),
            )
            for v in self.active_vouchers
        )
        return (self.currency, today, cats, tuple(visible_prods), menus, vouchers, tuple(sorted(self.extra_product_ids)))

    def _reset_spinboxes(self) -> None:
        """Reset all existing product, menu and voucher spinbox quantities to zero without destroying widgets. In: none. Out: None."""
        for sb in self.prod_spinboxes.values():
            sb.reset()
        for sb in self.menu_spinboxes.values():
            sb.reset()
        for sb in self.v_used_spinboxes.values():
            sb.max = 100
            sb.reset()
        for sb in self.v_sold_spinboxes.values():
            sb.reset()

    def reload_catalog(self) -> None:
        """Reload active categories, products, menus and vouchers from datacenter; rebuild panels only if catalog changed. In: none. Out: None."""
        self.currency = self.app.project_settings.get("currency", "€")
        self.all_categories = {int(c["cat_id"]): c for c in self.dc.get_table_dicts("categories")}
        self.all_products = {int(p["prod_id"]): p for p in self.dc.get_table_dicts("products")}
        self._prod_cats = {pid: int(p["category_id"]) for pid, p in self.all_products.items()}
        self.active_menus = self.dc.get_table_dicts("menu_discounts", active_only=True)
        self._menus_by_id = {int(m["menu_id"]): str(m["menu_name"]) for m in self.active_menus}
        self.menu_rules = self.dc.get_table_dicts("menu_rules")
        self._menu_final_prices = {
            int(m["menu_id"]): float(self.dc.compute_menu_prices(int(m["menu_id"]))["final_price"])
            for m in self.active_menus
        }

        today = date.today()
        all_vouchers = self.dc.get_table_dicts("voucher_types")
        self.active_vouchers = [v for v in all_vouchers if is_voucher_valid_on_date(v, today)]
        self.vouchers_by_id = {int(v["voucher_id"]): v for v in all_vouchers}

        current_prices = {pid: float(p["prod_price"]) for pid, p in self.all_products.items()}
        if self.editing_invoice_id is None:
            self.active_prices = current_prices
            self.historical_menu_discounts = {int(m["menu_id"]): float(m["discount_amount"]) for m in self.active_menus}
            self.historical_voucher_values = {int(v["voucher_id"]): float(v["value"]) for v in all_vouchers}
            self.historical_voucher_prices = {int(v["voucher_id"]): float(v["price"]) for v in all_vouchers}

        sig = self._compute_catalog_signature(today)
        if sig != self._last_catalog_signature:
            self._rebuild_products_panel()
            self._rebuild_menus_panel()
            self._rebuild_vouchers_panel()
            self._last_catalog_signature = sig
            self._catalog_rebuild_count += 1
        else:
            self._reset_spinboxes()

        self._refresh_invoice_dropdown()
        self._update_summary_title()
        self.update_totals_ui()

    def update_currency(self) -> None:
        """Update currency symbols across spinbox labels and summary totals without resetting the current order. In: none. Out: None."""
        self.currency = self.app.project_settings.get("currency", "€")
        for pid, sb in self.prod_spinboxes.items():
            prod = self.all_products.get(pid)
            if not prod:
                continue
            price = self.active_prices.get(pid, float(prod["prod_price"]))
            suffix = " [off]" if not prod["is_active"] else ""
            sb.set_text(f"{prod['prod_name']}{suffix} — {self.currency} {price:.2f}")
        for menu in self.active_menus:
            mid = int(menu["menu_id"])
            sb = self.menu_spinboxes.get(mid)
            if sb is None:
                continue
            disc = self.historical_menu_discounts.get(mid, float(menu["discount_amount"]))
            final_price = self._menu_final_prices.get(mid, 0.0)
            sb.set_text(f"{menu['menu_name']} (-{self.currency} {disc:.2f} | {self.currency} {final_price:.2f})")
        for v in self.active_vouchers:
            vid = int(v["voucher_id"])
            val = self.historical_voucher_values.get(vid, float(v["value"]))
            prc = self.historical_voucher_prices.get(vid, float(v["price"]))
            if vid in self.v_used_spinboxes:
                self.v_used_spinboxes[vid].set_text(f"{v['voucher_name']}  [-{self.currency} {val:.2f}]")
            if vid in self.v_sold_spinboxes:
                self.v_sold_spinboxes[vid].set_text(f"{v['voucher_name']}  [+{self.currency} {prc:.2f}]")
        if self._last_catalog_signature is not None:
            self._last_catalog_signature = (self.currency, *self._last_catalog_signature[1:])
        self.update_totals_ui()

    def _rebuild_products_panel(self) -> None:
        """Build 2-column category cards with product spinboxes. In: none. Out: None."""
        for child in self.products_scroll.winfo_children():
            child.destroy()
        self.prod_spinboxes = {}

        visible_prods = [
            p for pid, p in self.all_products.items() if p["is_active"] or pid in self.extra_product_ids
        ]
        if not visible_prods:
            ctk.CTkLabel(
                self.products_scroll,
                text=t("pos.empty_products"),
                font=("Segoe UI", 13),
                text_color=("gray40", "gray65"),
            ).grid(row=0, column=0, padx=20, pady=40)
            return

        by_cat: dict[int, list[dict]] = {}
        for p in visible_prods:
            by_cat.setdefault(int(p["category_id"]), []).append(p)

        # Greedy 2-column bin packing
        num_cols = 2
        col_frames = []
        for i in range(num_cols):
            self.products_scroll.grid_columnconfigure(i, weight=1)
            cf = ctk.CTkFrame(self.products_scroll, fg_color="transparent")
            cf.grid(row=0, column=i, sticky="nsew", padx=4, pady=4)
            cf.grid_columnconfigure(0, weight=1)
            col_frames.append(cf)

        col_counts = [0] * num_cols
        col_rows = [0] * num_cols
        sorted_cids = sorted(by_cat.keys(), key=lambda c: len(by_cat[c]), reverse=True)

        for cid in sorted_cids:
            col_i = col_counts.index(min(col_counts))
            cat = self.all_categories.get(cid, {"cat_name": f"Cat #{cid}", "color": "#3B8ED0"})
            accent = cat.get("color") or "#3B8ED0"

            card = ctk.CTkFrame(col_frames[col_i], corner_radius=8)
            card.grid(row=col_rows[col_i], column=0, sticky="ew", pady=(0, 8))
            card.grid_columnconfigure(0, weight=1)
            col_rows[col_i] += 1
            col_counts[col_i] += len(by_cat[cid])

            hdr = ctk.CTkFrame(card, fg_color=accent, corner_radius=6, height=28)
            hdr.grid(row=0, column=0, sticky="ew", padx=4, pady=(4, 4))
            ctk.CTkLabel(hdr, text=str(cat["cat_name"]), font=("Segoe UI", 13, "bold"), text_color="white").grid(
                row=0, column=0, sticky="w", padx=10, pady=3
            )

            for r_idx, prod in enumerate(by_cat[cid], start=1):
                pid = int(prod["prod_id"])
                price = self.active_prices.get(pid, float(prod["prod_price"]))
                suffix = " [off]" if not prod["is_active"] else ""
                label = f"{prod['prod_name']}{suffix} — {self.currency} {price:.2f}"
                sb = CTkSpinbox(
                    card,
                    text=label,
                    value=0,
                    min_value=0,
                    max_value=200,
                    step_value=1,
                    sep="",
                    callback_fun=self.on_product_qty_changed,
                )
                sb.grid(row=r_idx, column=0, sticky="ew", padx=4, pady=2)
                self.prod_spinboxes[pid] = sb

    def _rebuild_menus_panel(self) -> None:
        """Build menu discount spinboxes with on-the-fly bundle price preview. In: none. Out: None."""
        for child in self.menus_scroll.winfo_children():
            child.destroy()
        self.menu_spinboxes = {}

        if not self.active_menus:
            ctk.CTkLabel(
                self.menus_scroll,
                text=t("pos.empty_menus"),
                font=("Segoe UI", 13),
                text_color=("gray40", "gray65"),
            ).grid(row=0, column=0, padx=20, pady=40)
            return

        for idx, menu in enumerate(self.active_menus):
            mid = int(menu["menu_id"])
            disc = self.historical_menu_discounts.get(mid, float(menu["discount_amount"]))
            final_price = self._menu_final_prices.get(mid, 0.0)
            label = f"{menu['menu_name']} (-{self.currency} {disc:.2f} | {self.currency} {final_price:.2f})"
            sb = CTkSpinbox(
                self.menus_scroll,
                text=label,
                value=0,
                min_value=0,
                max_value=100,
                step_value=1,
                sep=" : ",
                callback_fun=self.on_menu_or_voucher_changed,
            )
            sb.grid(row=idx, column=0, sticky="ew", padx=6, pady=4)
            self.menu_spinboxes[mid] = sb

    def _rebuild_vouchers_panel(self) -> None:
        """Build Use Voucher and Buy Voucher spinbox lists. In: none. Out: None."""
        for container in (self.v_used_scroll, self.v_sold_scroll):
            for child in container.winfo_children():
                child.destroy()
        self.v_used_spinboxes = {}
        self.v_sold_spinboxes = {}

        if not self.active_vouchers:
            ctk.CTkLabel(self.v_used_scroll, text=t("pos.empty_vouchers"), text_color=("gray40", "gray65")).grid(
                row=0, column=0, padx=12, pady=24
            )
            ctk.CTkLabel(self.v_sold_scroll, text=t("pos.empty_vouchers"), text_color=("gray40", "gray65")).grid(
                row=0, column=0, padx=12, pady=24
            )
            return

        for idx, v in enumerate(self.active_vouchers):
            vid = int(v["voucher_id"])
            val = self.historical_voucher_values.get(vid, float(v["value"]))
            prc = self.historical_voucher_prices.get(vid, float(v["price"]))

            sb_use = CTkSpinbox(
                self.v_used_scroll,
                text=f"{v['voucher_name']}  [-{self.currency} {val:.2f}]",
                value=0,
                min_value=0,
                max_value=100,
                step_value=1,
                sep="",
                callback_fun=self.on_menu_or_voucher_changed,
            )
            sb_use.grid(row=idx, column=0, sticky="ew", padx=4, pady=3)
            self.v_used_spinboxes[vid] = sb_use

            sb_buy = CTkSpinbox(
                self.v_sold_scroll,
                text=f"{v['voucher_name']}  [+{self.currency} {prc:.2f}]",
                value=0,
                min_value=0,
                max_value=100,
                step_value=1,
                sep="",
                callback_fun=self.on_menu_or_voucher_changed,
            )
            sb_buy.grid(row=idx, column=0, sticky="ew", padx=4, pady=3)
            self.v_sold_spinboxes[vid] = sb_buy

    def _get_product_qtys(self) -> dict[int, int]:
        """Read valid positive product quantities from spinboxes. In: none. Out: dict[int, int]."""
        return {pid: val for pid, sb in self.prod_spinboxes.items() if (val := sb.parse_int()) is not None and val > 0}

    def _get_menu_qtys(self) -> dict[int, int]:
        """Read valid positive menu quantities from spinboxes. In: none. Out: dict[int, int]."""
        return {mid: val for mid, sb in self.menu_spinboxes.items() if (val := sb.parse_int()) is not None and val > 0}

    def _get_voucher_used_qtys(self) -> dict[int, int]:
        """Read valid positive redeemed voucher quantities. In: none. Out: dict[int, int]."""
        return {vid: val for vid, sb in self.v_used_spinboxes.items() if (val := sb.parse_int()) is not None and val > 0}

    def _get_voucher_sold_qtys(self) -> dict[int, int]:
        """Read valid positive purchased voucher quantities. In: none. Out: dict[int, int]."""
        return {vid: val for vid, sb in self.v_sold_spinboxes.items() if (val := sb.parse_int()) is not None and val > 0}

    def _collect_qty_state(self) -> tuple[dict[int, int], dict[int, int], dict[int, int], dict[int, int], list[str]]:
        """Validate all spinbox quantities against integer type and [min, max] limits without altering typed text. In: none. Out: (prod_qtys, menu_qtys, v_used, v_sold, errors)."""
        menus_by_id = self._menus_by_id
        groups = [
            (
                self.prod_spinboxes,
                lambda pid: str(self.all_products.get(pid, {}).get("prod_name", f"#{pid}")),
                {},
            ),
            (
                self.menu_spinboxes,
                lambda mid: menus_by_id.get(mid, f"Menu #{mid}"),
                {},
            ),
            (
                self.v_used_spinboxes,
                lambda vid: f"{self.vouchers_by_id.get(vid, {}).get('voucher_name', f'Voucher #{vid}')} ({t('pos.use_voucher')})",
                {},
            ),
            (
                self.v_sold_spinboxes,
                lambda vid: f"{self.vouchers_by_id.get(vid, {}).get('voucher_name', f'Voucher #{vid}')} ({t('pos.buy_voucher')})",
                {},
            ),
        ]
        errors: list[str] = []
        for spinboxes, name_fn, out in groups:
            for item_id, sb in spinboxes.items():
                val = sb.parse_int()
                if val is None:
                    errors.append(t("pos.error.invalid_qty", item=name_fn(item_id), min=int(sb.min), max=int(sb.max)))
                elif val > 0:
                    out[item_id] = val
        return groups[0][2], groups[1][2], groups[2][2], groups[3][2], errors

    def _sync_voucher_limits(
        self,
        clamp: bool = True,
        prod_qtys: dict[int, int] | None = None,
        menu_qtys: dict[int, int] | None = None,
    ) -> None:
        """Update Use Voucher spinbox max limits; optionally clamp existing valid values when product/menu counts drop. In: clamp (bool), prod_qtys, menu_qtys. Out: None."""
        if prod_qtys is None:
            prod_qtys = self._get_product_qtys()
        if menu_qtys is None:
            menu_qtys = self._get_menu_qtys()
        for vid, sb in self.v_used_spinboxes.items():
            voucher = self.vouchers_by_id.get(vid)
            if not voucher:
                continue
            limit = max_usable_voucher_qty(voucher, prod_qtys, menu_qtys, self._prod_cats)
            sb.max = 100 if limit is None else limit
            if clamp:
                val = sb.parse_int()
                if val is not None and val > sb.max:
                    sb.set(sb.max)

    def on_product_qty_changed(self) -> None:
        """Recalculate phantom menus (if autofill enabled), voucher limits and totals. In: none. Out: None."""
        prod_qtys = self._get_product_qtys()
        if self.autofill_var.get():
            phantom = compute_phantom_menus(prod_qtys, self.active_menus, self.menu_rules)
            for mid, sb in self.menu_spinboxes.items():
                sb.set(phantom.get(mid, 0))
            self._sync_voucher_limits(clamp=True, prod_qtys=prod_qtys, menu_qtys={mid: q for mid, q in phantom.items() if q > 0})
        else:
            self._sync_voucher_limits(clamp=True, prod_qtys=prod_qtys)
        self.update_totals_ui()

    def on_autofill_toggle(self) -> None:
        """Recompute menus immediately when autofill is turned back on. In: none. Out: None."""
        if self.autofill_var.get():
            self.on_product_qty_changed()

    def on_menu_or_voucher_changed(self) -> None:
        """Update voucher limits (without overwriting typed values) and refresh totals. In: none. Out: None."""
        self._sync_voucher_limits(clamp=False)
        self.update_totals_ui()

    def on_tab_switch(self, label: str) -> None:
        """Switch visible main canvas panel according to segmented button selection. In: label (str). Out: None."""
        if label == t("pos.tab.menus"):
            self._show_canvas_panel("menus")
        elif label == t("pos.tab.vouchers"):
            self._show_canvas_panel("vouchers")
        else:
            self._show_canvas_panel("products")

    def _update_tab_badges(self, menu_count: int, voucher_count: int) -> None:
        """Display active Menu and Voucher counts next to the tab switcher without resetting selection. In: menu_count (int), voucher_count (int). Out: None."""
        parts = []
        if menu_count > 0:
            parts.append(f"{t('pos.tab.menus')} ({menu_count})")
        if voucher_count > 0:
            parts.append(f"{t('pos.tab.vouchers')} ({voucher_count})")
        self.tab_badge_var.set(" · ".join(parts))

    def _parse_special_discount(self) -> float | None:
        """Parse and validate special_discount entry using the shared rule (finite and >= 0, empty -> 0.0). In: none. Out: float | None."""
        raw = self.special_disc_entry.get().strip().replace(",", ".")
        if not raw:
            return 0.0
        try:
            val = float(raw)
        except ValueError:
            return None
        if not math.isfinite(val) or val < 0.0:
            return None
        return 0.0 if val == 0.0 else val

    def update_totals_ui(self) -> None:
        """Recompute order totals and update summary labels, tab badges and Confirm button state. In: none. Out: None."""
        prod_qtys, menu_qtys, v_used, v_sold, qty_errors = self._collect_qty_state()
        spec_disc = self._parse_special_discount()

        totals = compute_invoice_totals(
            product_qtys=prod_qtys,
            product_prices=self.active_prices,
            menu_qtys=menu_qtys,
            menu_discounts=self.historical_menu_discounts,
            voucher_used_qtys=v_used,
            voucher_values=self.historical_voucher_values,
            voucher_sold_qtys=v_sold,
            voucher_prices=self.historical_voucher_prices,
            special_discount=spec_disc if spec_disc is not None else 0.0,
            order_as_voucher=self.as_voucher_var.get(),
        )

        self.items_var.set(str(totals["n_products"]))
        self.subtotal_var.set(f"{self.currency} {totals['base_price']:.2f}")
        invalid_msg = t("pos.error.invalid_discount")
        if spec_disc is None:
            self.discounts_var.set(invalid_msg)
            self.discounts_label.configure(text_color=("#C62828", "#EF5350"))
            self.total_var.set("--")
            self.status_var.set(invalid_msg)
        else:
            self.discounts_var.set(f"-{self.currency} {totals['total_discounts']:.2f}")
            self.discounts_label.configure(text_color=self._default_disc_color)
            if qty_errors:
                self.total_var.set("--")
            elif self.as_voucher_var.get():
                self.total_var.set(f"{self.currency} 0.00 {t('pos.complimentary_badge')}")
            else:
                self.total_var.set(f"{self.currency} {totals['final_price']:.2f}")
            if self.status_var.get() == invalid_msg:
                self.status_var.set("")

        if qty_errors:
            self.qty_error_var.set(qty_errors[0])
            self.qty_error_label.grid()
            if spec_disc is not None:
                self.status_var.set(qty_errors[0])
        else:
            if self.qty_error_var.get():
                if self.status_var.get() == self.qty_error_var.get():
                    self.status_var.set("")
                self.qty_error_var.set("")
            self.qty_error_label.grid_remove()

        self._update_tab_badges(sum(menu_qtys.values()), sum(v_used.values()) + sum(v_sold.values()))
        has_items = totals["n_products"] > 0 or sum(v_sold.values()) > 0
        can_confirm = (
            not qty_errors
            and spec_disc is not None
            and has_items
            and (self.mode != "update" or self.editing_invoice_id is not None)
        )
        self.confirm_btn.configure(state="normal" if can_confirm else "disabled")
        if hasattr(self, "reprint_btn"):
            self.reprint_btn.configure(state="normal" if self.editing_invoice_id is not None else "disabled")

    def _update_summary_title(self) -> None:
        """Update the order number header in the summary card. In: none. Out: None."""
        inv_id = self.editing_invoice_id if self.editing_invoice_id is not None else self.dc.next_id("invoices")
        self.summary_title_var.set(t("pos.summary_title", id=str(inv_id).zfill(3)))

    def _refresh_invoice_dropdown(self) -> None:
        """Populate the searchable invoice selector with existing invoice IDs and clear stale selection. In: none. Out: None."""
        ids = [str(int(inv_id)).zfill(3) for inv_id in self.dc.database["invoices"]["invoice_id"].to_list()]
        self.invoice_search.configure_values(list(reversed(ids)))
        if self.invoice_search.get().strip() not in ids:
            self.invoice_search.set("")

    def on_mode_change(self, selected_label: str) -> None:
        """Switch between New Order and Edit Order modes. In: selected_label (str). Out: None."""
        self.mode = self._mode_label_to_key.get(selected_label, "new")
        if self.mode == "update":
            self.on_clear_click()
            self.confirm_btn.configure(text=t("pos.update_confirm"))
            self.update_controls.grid()
        else:
            self.update_controls.grid_remove()
            self.confirm_btn.configure(text=t("pos.confirm"))
            self.on_clear_click()

    def on_load_invoice_click(self) -> None:
        """Load an existing invoice into the POS preserving historical unit prices. In: none. Out: None."""
        raw_id = self.invoice_search.get().strip()
        if not raw_id:
            return
        try:
            inv_id = int(raw_id)
        except ValueError:
            return

        bundle = self.dc.get_invoice_bundle(inv_id)
        if bundle is None:
            CTkMessagebox(title=t("common.warning"), message=f"Invoice #{inv_id} not found.", icon="warning")
            return

        inv = bundle["invoice"]
        self.editing_invoice_id = inv_id
        current_prices = {pid: float(p["prod_price"]) for pid, p in self.all_products.items()}
        self.active_prices = resolve_update_prices(bundle["orders_products"], current_prices)
        self.extra_product_ids = {int(r["prod_id"]) for r in bundle["orders_products"]}

        self.historical_menu_discounts = {int(m["menu_id"]): float(m["discount_amount"]) for m in self.active_menus}
        all_vouchers = list(self.vouchers_by_id.values())
        self.historical_voucher_values = {int(v["voucher_id"]): float(v["value"]) for v in all_vouchers}
        self.historical_voucher_prices = {int(v["voucher_id"]): float(v["price"]) for v in all_vouchers}

        for r in bundle["orders_menu_used"]:
            self.historical_menu_discounts[int(r["menu_id"])] = float(r["unit_discount"])
        for r in bundle["orders_voucher_used"]:
            self.historical_voucher_values[int(r["voucher_id"])] = float(r["voucher_value"])
        for r in bundle["orders_voucher_sold"]:
            self.historical_voucher_prices[int(r["voucher_id"])] = float(r["unit_price"])

        self.reload_catalog()
        self.autofill_var.set(False)

        for r in bundle["orders_products"]:
            pid = int(r["prod_id"])
            if pid in self.prod_spinboxes:
                self.prod_spinboxes[pid].set(int(r["qty"]))
        for r in bundle["orders_menu_used"]:
            mid = int(r["menu_id"])
            if mid in self.menu_spinboxes:
                self.menu_spinboxes[mid].set(int(r["qty"]))
        for r in bundle["orders_voucher_used"]:
            vid = int(r["voucher_id"])
            if vid in self.v_used_spinboxes:
                self.v_used_spinboxes[vid].set(int(r["qty"]))
        for r in bundle["orders_voucher_sold"]:
            vid = int(r["voucher_id"])
            if vid in self.v_sold_spinboxes:
                self.v_sold_spinboxes[vid].set(int(r["qty"]))

        self.customer_entry.delete(0, "end")
        self.customer_entry.insert(0, str(inv.get("customer_name") or ""))
        self.table_combo.set(str(inv.get("table_id") or ""))
        self.payment_combo.set(self._pay_key_to_label.get(str(inv.get("payment_method", "cash")), t("payment.cash")))
        self.special_disc_entry.delete(0, "end")
        self.special_disc_entry.insert(0, f"{float(inv.get('special_discount') or 0.0):.2f}")
        self.as_voucher_var.set(bool(inv.get("order_as_voucher", False)))
        self.date_picker.date_entry.delete(0, "end")
        self.date_picker.date_entry.insert(0, str(inv["ts_date"]))
        self.notes_box.delete("1.0", "end")
        self.notes_box.insert("1.0", str(inv.get("notes") or ""))

        self._update_summary_title()
        self.update_totals_ui()
        self.status_var.set(t("pos.status.loaded", id=str(inv_id).zfill(3)))

    def on_confirm_click(self) -> None:
        """Validate and atomically save the current order (new or update), then clear. In: none. Out: None."""
        if self.mode == "update" and self.editing_invoice_id is None:
            return
        prod_qtys, menu_qtys, v_used, v_sold, qty_errors = self._collect_qty_state()
        if qty_errors:
            CTkMessagebox(title=t("common.warning"), message="\n".join(qty_errors), icon="warning")
            return

        if not prod_qtys and not v_sold:
            CTkMessagebox(title=t("common.warning"), message=t("pos.error.empty_order"), icon="warning")
            return

        spec_disc = self._parse_special_discount()
        if spec_disc is None:
            CTkMessagebox(title=t("common.warning"), message=t("pos.error.invalid_discount"), icon="warning")
            return

        try:
            order_date = date.fromisoformat(self.date_picker.get_date().strip())
        except ValueError:
            CTkMessagebox(title=t("common.warning"), message=t("pos.error.invalid_date"), icon="warning")
            return

        v_errors = validate_voucher_usage(v_used, prod_qtys, menu_qtys, self.vouchers_by_id, self._prod_cats)
        if v_errors:
            CTkMessagebox(title=t("common.warning"), message="\n".join(v_errors), icon="warning")
            return

        totals = compute_invoice_totals(
            product_qtys=prod_qtys,
            product_prices=self.active_prices,
            menu_qtys=menu_qtys,
            menu_discounts=self.historical_menu_discounts,
            voucher_used_qtys=v_used,
            voucher_values=self.historical_voucher_values,
            voucher_sold_qtys=v_sold,
            voucher_prices=self.historical_voucher_prices,
            special_discount=spec_disc,
            order_as_voucher=self.as_voucher_var.get(),
        )

        now_time = datetime.now().strftime("%H:%M:%S")
        invoice_payload = {
            "base_price": totals["base_price"],
            "total_discounts": totals["total_discounts"],
            "final_price": totals["final_price"],
            "ts_date": order_date,
            "ts_time": now_time,
            "order_as_voucher": self.as_voucher_var.get(),
            "customer_name": self.customer_entry.get().strip(),
            "payment_method": self._pay_label_to_key[self.payment_combo.get()],
            "table_id": self.table_combo.get().strip(),
            "notes": self.notes_box.get("1.0", "end").strip(),
            "special_discount": round(spec_disc, 2),
        }
        prod_rows = [{"prod_id": pid, "qty": qty, "unit_price": self.active_prices[pid]} for pid, qty in prod_qtys.items()]
        menu_rows = [{"menu_id": mid, "qty": qty, "unit_discount": self.historical_menu_discounts[mid]} for mid, qty in menu_qtys.items()]
        vu_rows = [{"voucher_id": vid, "qty": qty, "voucher_value": self.historical_voucher_values[vid]} for vid, qty in v_used.items()]
        vs_rows = [{"voucher_id": vid, "qty": qty, "unit_price": self.historical_voucher_prices[vid]} for vid, qty in v_sold.items()]

        was_update = self.editing_invoice_id is not None
        try:
            saved_id = self.dc.save_invoice_atomic(
                invoice=invoice_payload,
                products_rows=prod_rows,
                menu_rows=menu_rows,
                voucher_used_rows=vu_rows,
                voucher_sold_rows=vs_rows,
                update_invoice_id=self.editing_invoice_id,
            )
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")
            return

        print_notices: list[str] = []
        if not was_update:
            order_ctx = self._build_print_context(saved_id, invoice_payload, prod_qtys, menu_qtys, v_used, v_sold)
            purchased_vouchers = [
                {
                    "name": self.vouchers_by_id[vid]["voucher_name"],
                    "qty": qty,
                    "unit_price": self.historical_voucher_prices[vid],
                    "printer_template": self.vouchers_by_id[vid]["printer_template"],
                }
                for vid, qty in v_sold.items()
            ]
            res = print_order_documents(
                project_dir=self.app.active_project_dir,
                printer_name=self.app.project_settings.get("printer_name"),
                receipt_copies=self.app.project_settings.get("receipt_copies", 1),
                order_ctx=order_ctx,
                purchased_vouchers=purchased_vouchers,
                receipt_template=self.app.project_settings.get("receipt_template", "default_receipt.json"),
            )
            print_notices = [*res.get("warnings", []), *res.get("errors", [])]

        self.on_clear_click()
        key = "pos.status.updated" if was_update else "pos.status.saved"
        self.status_var.set(t(key, id=str(saved_id).zfill(3), time=now_time[:5]))
        if print_notices:
            CTkMessagebox(
                title=t("common.warning"),
                message=t("pos.print_error", id=str(saved_id).zfill(3), error="\n".join(print_notices)),
                icon="warning",
            )

    def _build_print_context(
        self,
        invoice_id: int,
        invoice_payload: dict,
        prod_qtys: dict[int, int],
        menu_qtys: dict[int, int],
        v_used: dict[int, int],
        v_sold: dict[int, int],
    ) -> dict:
        """Build printable context dictionary from order quantities and metadata. In: invoice_id, invoice_payload, qty dicts. Out: context dict."""
        menus_by_id = {int(m["menu_id"]): m for m in self.dc.get_table_dicts("menu_discounts")}
        vouchers_summary = []
        for vid, qty in v_used.items():
            v = self.vouchers_by_id.get(vid, {"voucher_name": f"Voucher #{vid}"})
            vouchers_summary.append({"name": f"{v['voucher_name']} (-)", "qty": qty, "amount": self.historical_voucher_values[vid] * qty})
        for vid, qty in v_sold.items():
            v = self.vouchers_by_id.get(vid, {"voucher_name": f"Voucher #{vid}"})
            vouchers_summary.append({"name": f"{v['voucher_name']} (+)", "qty": qty, "amount": self.historical_voucher_prices[vid] * qty})

        return {
            "invoice_id": invoice_id,
            "currency": self.currency,
            "timestamp": f"{invoice_payload['ts_date']} {invoice_payload['ts_time']}",
            "customer_name": invoice_payload.get("customer_name", ""),
            "table_id": invoice_payload.get("table_id", ""),
            "payment_method": t(f"payment.{invoice_payload.get('payment_method', 'cash')}"),
            "base_price": invoice_payload["base_price"],
            "total_discounts": invoice_payload["total_discounts"],
            "final_price": invoice_payload["final_price"],
            "notes": invoice_payload.get("notes", ""),
            "products": [
                {"name": self.all_products[pid]["prod_name"], "qty": qty, "unit_price": self.active_prices[pid]}
                for pid, qty in prod_qtys.items()
            ],
            "menus": [
                {"name": menus_by_id.get(mid, {"menu_name": f"Menu #{mid}"})["menu_name"], "qty": qty, "unit_discount": self.historical_menu_discounts[mid]}
                for mid, qty in menu_qtys.items()
            ],
            "vouchers": vouchers_summary,
        }

    def on_reprint_click(self) -> None:
        """Reprint receipt for the currently loaded invoice without re-saving or re-issuing vouchers. In: none. Out: None."""
        if self.editing_invoice_id is None:
            return
        bundle = self.dc.get_invoice_bundle(self.editing_invoice_id)
        if bundle is None:
            return
        inv = bundle["invoice"]
        prod_qtys = {int(r["prod_id"]): int(r["qty"]) for r in bundle["orders_products"]}
        menu_qtys = {int(r["menu_id"]): int(r["qty"]) for r in bundle["orders_menu_used"]}
        v_used = {int(r["voucher_id"]): int(r["qty"]) for r in bundle["orders_voucher_used"]}
        v_sold = {int(r["voucher_id"]): int(r["qty"]) for r in bundle["orders_voucher_sold"]}
        ctx = self._build_print_context(self.editing_invoice_id, inv, prod_qtys, menu_qtys, v_used, v_sold)
        printer_name = self.app.project_settings.get("printer_name")
        if not printer_name:
            CTkMessagebox(title=t("common.warning"), message=t("printer.no_printer"), icon="warning")
            return
        res = print_order_documents(
            project_dir=self.app.active_project_dir,
            printer_name=printer_name,
            receipt_copies=self.app.project_settings.get("receipt_copies", 1),
            order_ctx=ctx,
            purchased_vouchers=[],
            receipt_template=self.app.project_settings.get("receipt_template", "default_receipt.json"),
        )
        notices = [*res.get("warnings", []), *res.get("errors", [])]
        if notices:
            CTkMessagebox(title=t("common.warning"), message="\n".join(notices), icon="warning")
        else:
            self.status_var.set(t("pos.status.reprinted", id=str(self.editing_invoice_id).zfill(3)))

    def on_clear_click(self) -> None:
        """Reset all POS inputs and reload current list prices without touching stored data. In: none. Out: None."""
        self.editing_invoice_id = None
        self.extra_product_ids = set()
        self.invoice_search.set("")
        self.autofill_var.set(True)
        self.customer_entry.delete(0, "end")
        self.table_combo.set("")
        self.payment_combo.set(t("payment.cash"))
        self.special_disc_entry.delete(0, "end")
        self.special_disc_entry.insert(0, "0.00")
        self.as_voucher_var.set(False)
        self.date_picker.date_entry.delete(0, "end")
        self.date_picker.date_entry.insert(0, date.today().isoformat())
        self.notes_box.delete("1.0", "end")
        self.reload_catalog()

    def on_delete_last_click(self) -> None:
        """Confirm and cascade-delete the last invoice from invoices and all orders_* tables. In: none. Out: None."""
        invoices = self.dc.get_table_dicts("invoices")
        if not invoices:
            self.status_var.set(t("pos.status.no_invoices"))
            return
        last_id = max(int(r["invoice_id"]) for r in invoices)
        bundle = self.dc.get_invoice_bundle(last_id)
        prod_count = sum(int(r["qty"]) for r in bundle["orders_products"]) if bundle else 0

        dialog = CTkMessagebox(
            title=t("common.warning"),
            message=t("pos.delete_last_confirm", id=str(last_id).zfill(3), count=prod_count),
            icon="warning",
            option_1=t("common.cancel"),
            option_2=t("common.ok"),
        )
        if dialog.get() != t("common.ok"):
            return
        try:
            deleted_id = self.dc.delete_last_invoice()
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")
            return
        self.on_clear_click()
        if deleted_id is not None:
            self.invoice_search.set("")
            self.status_var.set(t("pos.status.deleted", id=str(deleted_id).zfill(3)))
