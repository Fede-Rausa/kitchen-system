# FLOW: DimensionsScreen -> tab add/edit/save -> dc.insert_row / update_row_by_pk / delete_row_by_pk -> app.on_dimensions_updated

from datetime import date, datetime
import customtkinter as ctk
from CTkColorPicker import AskColor
from CTkMessagebox import CTkMessagebox
from ks.datacenter.pos_logic import compute_recipe_cost
from ks.i18n.translator import t
from ks.ui.ks_dimension_dialogs import MenuRulesDialog, RecipeIngredientsDialog, UOM_OPTIONS

PRIMARY_GREEN = "#2E7D32"
PRIMARY_GREEN_HOVER = "#1B5E20"
DANGER_RED = "#C62828"
DANGER_RED_HOVER = "#8E0000"
VOUCHER_TYPES = ["custom", "product", "menu", "category"]


class _BaseTableTab(ctk.CTkFrame):
    """Reusable table editor with toolbar (add, search, show inactive), fixed header and save bar."""

    def __init__(self, master, app, table_name: str, add_label_key: str, columns: list[tuple[str, int]], has_active: bool = True):
        """Initialize a unified CRUD tab. In: master, app (App), table_name (str), add_label_key (str), columns (list[(label, weight)]), has_active (bool). Out: None."""
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.dc = app.dc
        self.table_name = table_name
        self.has_active = has_active
        self.row_entries: list[dict] = []
        self.deleted_pks: list[int] = []
        self.dirty = False

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.build_toolbar(add_label_key)
        self.build_header_row(columns)
        self.scroll = ctk.CTkScrollableFrame(self, corner_radius=6)
        self.scroll.grid(row=2, column=0, sticky="nsew", padx=6, pady=4)
        self.scroll.grid_columnconfigure(0, weight=1)
        self.build_footer()
        self.reload()

    def build_toolbar(self, add_label_key: str) -> None:
        """Build top bar with Add button, search entry and Show Inactive toggle. In: add_label_key (str). Out: None."""
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 4))
        bar.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(bar, text=t(add_label_key), height=34, command=self.on_add_click).grid(
            row=0, column=0, padx=(0, 8)
        )
        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._apply_visibility_filter())
        ctk.CTkEntry(bar, textvariable=self.search_var, placeholder_text=t("common.search")).grid(
            row=0, column=1, sticky="ew", padx=4
        )
        self.show_inactive_var = ctk.BooleanVar(value=False)
        if self.has_active:
            ctk.CTkCheckBox(
                bar,
                text=t("dim.show_inactive"),
                variable=self.show_inactive_var,
                command=self._apply_visibility_filter,
            ).grid(row=0, column=2, padx=(8, 0))

    def build_header_row(self, columns: list[tuple[str, int]]) -> None:
        """Build fixed column headers aligned above the scrollable list. In: columns (list[(label, weight)]). Out: None."""
        hdr = ctk.CTkFrame(self, corner_radius=6, fg_color=("gray85", "gray20"))
        hdr.grid(row=1, column=0, sticky="ew", padx=6, pady=(2, 2))
        for idx, (label, weight) in enumerate(columns):
            hdr.grid_columnconfigure(idx, weight=weight)
            ctk.CTkLabel(hdr, text=label, font=("Segoe UI", 12, "bold"), anchor="w").grid(
                row=0, column=idx, sticky="ew", padx=6, pady=4
            )

    def build_footer(self) -> None:
        """Build bottom status, unsaved indicator, Reset and Save buttons. In: none. Out: None."""
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.grid(row=3, column=0, sticky="ew", padx=6, pady=(4, 6))
        foot.grid_columnconfigure(0, weight=1)

        self.status_var = ctk.StringVar(value="")
        ctk.CTkLabel(foot, textvariable=self.status_var, anchor="w", font=("Segoe UI", 11), text_color=("gray35", "gray70")).grid(
            row=0, column=0, sticky="ew"
        )
        self.unsaved_label = ctk.CTkLabel(foot, text="", font=("Segoe UI", 11, "bold"), text_color="#E67E22")
        self.unsaved_label.grid(row=0, column=1, padx=(8, 12))

        ctk.CTkButton(foot, text=t("dim.reset"), width=100, command=self.reload).grid(row=0, column=2, padx=(0, 8))
        ctk.CTkButton(
            foot,
            text=t("dim.save"),
            width=140,
            font=("Segoe UI", 13, "bold"),
            fg_color=PRIMARY_GREEN,
            hover_color=PRIMARY_GREEN_HOVER,
            command=self.on_save_click,
        ).grid(row=0, column=3)

    def mark_dirty(self) -> None:
        """Show the unsaved changes indicator. In: none. Out: None."""
        self.dirty = True
        self.unsaved_label.configure(text=t("dim.unsaved"))

    def clear_dirty(self) -> None:
        """Clear the unsaved changes indicator. In: none. Out: None."""
        self.dirty = False
        self.unsaved_label.configure(text="")

    def reload(self) -> None:
        """Reload all rows from datacenter and redraw widgets. In: none. Out: None."""
        for child in self.scroll.winfo_children():
            child.destroy()
        self.row_entries = []
        self.deleted_pks = []
        self.clear_dirty()
        self.refresh_lookups()
        for row in self.dc.get_table_dicts(self.table_name):
            self._append_row_widget(row)
        self._apply_visibility_filter()

    def refresh_lookups(self) -> None:
        """Hook for subclasses to refresh dropdown options before rendering. In: none. Out: None."""

    def on_add_click(self) -> None:
        """Add an empty editable row and mark tab dirty. In: none. Out: None."""
        if not self.can_add_row():
            return
        self._append_row_widget(None)
        self.mark_dirty()
        self._apply_visibility_filter()

    def can_add_row(self) -> bool:
        """Check prerequisites before adding a row. In: none. Out: bool."""
        return True

    def _append_row_widget(self, row_data: dict | None) -> None:
        """Create one row frame via build_row_widgets. In: row_data (dict|None). Out: None."""
        frame = ctk.CTkFrame(self.scroll, corner_radius=6)
        entry = self.build_row_widgets(frame, row_data)
        entry["frame"] = frame
        self.row_entries.append(entry)

    def _apply_visibility_filter(self) -> None:
        """Filter visible rows by search text and Show Inactive toggle. In: none. Out: None."""
        query = self.search_var.get().strip().lower()
        show_inactive = self.show_inactive_var.get()
        visible_idx = 0
        for entry in self.row_entries:
            is_act = entry.get("active_var").get() if entry.get("active_var") is not None else True
            text = entry["search_text"]().lower()
            visible = (show_inactive or is_act) and (query in text)
            if visible:
                entry["frame"].grid(row=visible_idx, column=0, sticky="ew", padx=2, pady=3)
                visible_idx += 1
            else:
                entry["frame"].grid_forget()

    def remove_entry(self, entry: dict) -> None:
        """Remove an unreferenced row or warn user to deactivate if referenced. In: entry (dict). Out: None."""
        pk_val = entry.get("pk")
        if pk_val is not None and self.dc.is_referenced(self.table_name, pk_val):
            dirty_tabs = self._find_other_dirty_tabs()
            msg = t("dim.cannot_delete_ref_dirty", tabs=", ".join(dirty_tabs)) if dirty_tabs else t("dim.cannot_delete_ref")
            CTkMessagebox(title=t("common.warning"), message=msg, icon="warning")
            return
        if pk_val is not None:
            self.deleted_pks.append(pk_val)
        entry["frame"].destroy()
        self.row_entries.remove(entry)
        self.mark_dirty()

    def _find_other_dirty_tabs(self) -> list[str]:
        """Return display names of other Dimensions tabs that have unsaved changes. In: none. Out: list[str]."""
        dims = getattr(self.app, "screens", {}).get("dimensions")
        if dims is None or not hasattr(dims, "tabs"):
            return []
        named_tabs = [(t(k), tab) for k, tab in dims.tabs.items()]
        if hasattr(dims, "expenses_tab"):
            named_tabs.append((t("dim.expenses_section"), dims.expenses_tab))
        if hasattr(dims, "inventory_tab"):
            named_tabs.append((t("dim.inventory_section"), dims.inventory_tab))
        return [label for label, tab in named_tabs if tab is not self and tab.dirty]

    def on_save_click(self) -> None:
        """Validate and persist all additions, updates and deletions via datacenter. In: none. Out: None."""
        try:
            for pk_val in self.deleted_pks:
                self.dc.delete_row_by_pk(self.table_name, pk_val)
            saved_count = 0
            for entry in self.row_entries:
                row_dict = self.extract_row(entry)
                pk_val = entry.get("pk")
                if pk_val is None:
                    self.dc.insert_row(self.table_name, row_dict)
                else:
                    self.dc.update_row_by_pk(self.table_name, pk_val, row_dict)
                saved_count += 1
            self.reload()
            self.status_var.set(t("dim.saved_ok", count=saved_count))
            self.app.on_dimensions_updated()
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def build_row_widgets(self, frame: ctk.CTkFrame, row_data: dict | None) -> dict:
        """Build widgets for one row (implemented by subclasses). In: frame, row_data (dict|None). Out: entry dict."""
        raise NotImplementedError

    def extract_row(self, entry: dict) -> dict:
        """Extract validated dict payload from row widgets (implemented by subclasses). In: entry (dict). Out: dict."""
        raise NotImplementedError


class _CategoriesTab(_BaseTableTab):
    """CRUD tab for categories (cat_name, color via CTkColorPicker, is_active)."""

    def __init__(self, master, app):
        """Initialize Categories tab. In: master, app (App). Out: None."""
        cols = [(t("dim.col.name"), 3), (t("dim.col.color"), 2), (t("dim.col.active"), 1), ("", 0)]
        super().__init__(master, app, "categories", "dim.add_category", cols)

    def build_row_widgets(self, frame: ctk.CTkFrame, row_data: dict | None) -> dict:
        """Create row widgets for a category. In: frame, row_data (dict|None). Out: entry dict."""
        frame.grid_columnconfigure(0, weight=3)
        frame.grid_columnconfigure(1, weight=2)
        frame.grid_columnconfigure(2, weight=1)

        name_entry = ctk.CTkEntry(frame)
        if row_data:
            name_entry.insert(0, str(row_data["cat_name"]))
        name_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        name_entry.grid(row=0, column=0, sticky="ew", padx=6, pady=4)

        color_state = {"value": (row_data.get("color") if row_data else None) or "#3B8ED0"}
        color_btn = ctk.CTkButton(frame, text=color_state["value"], fg_color=color_state["value"], text_color="white", width=110)

        def pick_color():
            picked = AskColor(initial_color=color_state["value"]).get()
            if picked:
                color_state["value"] = picked
                color_btn.configure(fg_color=picked, text=picked)
                self.mark_dirty()

        color_btn.configure(command=pick_color)
        color_btn.grid(row=0, column=1, padx=6, pady=4)

        active_var = ctk.BooleanVar(value=bool(row_data["is_active"]) if row_data else True)
        ctk.CTkSwitch(frame, text="", variable=active_var, command=self.mark_dirty).grid(row=0, column=2, padx=6, pady=4)

        entry = {
            "pk": int(row_data["cat_id"]) if row_data else None,
            "name": name_entry,
            "color": color_state,
            "active_var": active_var,
            "search_text": lambda: name_entry.get(),
        }
        ctk.CTkButton(frame, text="X", width=32, fg_color=DANGER_RED, hover_color=DANGER_RED_HOVER, command=lambda: self.remove_entry(entry)).grid(
            row=0, column=3, padx=6, pady=4
        )
        return entry

    def extract_row(self, entry: dict) -> dict:
        """Extract category dict from row widgets. In: entry (dict). Out: dict."""
        name = entry["name"].get().strip()
        if not name:
            raise ValueError("Category name cannot be empty.")
        return {"cat_name": name, "color": entry["color"]["value"], "is_active": entry["active_var"].get()}


class _ProductsTab(_BaseTableTab):
    """CRUD tab for products (prod_name, prod_price, category_id, is_active)."""

    def __init__(self, master, app):
        """Initialize Products tab. In: master, app (App). Out: None."""
        cols = [(t("dim.col.name"), 3), (t("dim.col.price"), 1), (t("dim.col.category"), 2), (t("dim.col.active"), 1), ("", 0)]
        super().__init__(master, app, "products", "dim.add_product", cols)

    def refresh_lookups(self) -> None:
        """Reload category lookup options and update existing dropdowns. In: none. Out: None."""
        cats = self.dc.get_table_dicts("categories")
        self.cat_label_to_id = {f"{c['cat_name']} (#{c['cat_id']})": int(c["cat_id"]) for c in cats}
        self.cat_id_to_label = {v: k for k, v in self.cat_label_to_id.items()}
        cat_labels = list(self.cat_label_to_id.keys()) or ["Generale"]
        for entry in getattr(self, "row_entries", []):
            combo = entry.get("category")
            if combo is not None:
                combo.configure(values=cat_labels)

    def can_add_row(self) -> bool:
        """Allow adding products even when no categories exist yet (defaults to Generale on save). In: none. Out: bool."""
        return True

    def build_row_widgets(self, frame: ctk.CTkFrame, row_data: dict | None) -> dict:
        """Create row widgets for a product. In: frame, row_data (dict|None). Out: entry dict."""
        frame.grid_columnconfigure(0, weight=3)
        frame.grid_columnconfigure(1, weight=1)
        frame.grid_columnconfigure(2, weight=2)
        frame.grid_columnconfigure(3, weight=1)

        name_entry = ctk.CTkEntry(frame)
        if row_data:
            name_entry.insert(0, str(row_data["prod_name"]))
        name_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        name_entry.grid(row=0, column=0, sticky="ew", padx=6, pady=4)

        price_entry = ctk.CTkEntry(frame, width=85)
        price_entry.insert(0, f"{float(row_data['prod_price']):.2f}" if row_data else "0.00")
        price_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        price_entry.grid(row=0, column=1, padx=6, pady=4)

        cat_labels = list(self.cat_label_to_id.keys()) or ["Generale"]
        cat_combo = ctk.CTkComboBox(frame, values=cat_labels, state="readonly", command=lambda _v: self.mark_dirty())
        cat_combo.set(self.cat_id_to_label.get(int(row_data["category_id"]), cat_labels[0]) if row_data else cat_labels[0])
        cat_combo.grid(row=0, column=2, sticky="ew", padx=6, pady=4)

        active_var = ctk.BooleanVar(value=bool(row_data["is_active"]) if row_data else True)
        ctk.CTkSwitch(frame, text="", variable=active_var, command=self.mark_dirty).grid(row=0, column=3, padx=6, pady=4)

        entry = {
            "pk": int(row_data["prod_id"]) if row_data else None,
            "name": name_entry,
            "price": price_entry,
            "category": cat_combo,
            "active_var": active_var,
            "search_text": lambda: f"{name_entry.get()} {cat_combo.get()}",
        }
        ctk.CTkButton(frame, text="X", width=32, fg_color=DANGER_RED, hover_color=DANGER_RED_HOVER, command=lambda: self.remove_entry(entry)).grid(
            row=0, column=4, padx=6, pady=4
        )
        return entry

    def on_save_click(self) -> None:
        """Pre-validate all product rows before creating 'Generale', and clean up 'Generale' if saving fails. In: none. Out: None."""
        try:
            for entry in self.row_entries:
                name = entry["name"].get().strip()
                if not name:
                    raise ValueError("Product name cannot be empty.")
                price = float(entry["price"].get().strip())
                if price < 0:
                    raise ValueError("Product price must be >= 0.")
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")
            return

        had_generale = any(
            str(c["cat_name"]).strip().lower() == "generale" for c in self.dc.get_table_dicts("categories")
        )
        super().on_save_click()
        # If save failed (tab still dirty) and 'Generale' was newly created without products, remove it
        if self.dirty and not had_generale:
            for c in self.dc.get_table_dicts("categories"):
                if str(c["cat_name"]).strip().lower() == "generale":
                    cid = int(c["cat_id"])
                    if not self.dc.is_referenced("categories", cid):
                        self.dc.delete_row_by_pk("categories", cid)
                        self.refresh_lookups()
                        self.app.on_dimensions_updated()

    def extract_row(self, entry: dict) -> dict:
        """Extract product dict from row widgets, creating 'Generale' on save if no category exists yet. In: entry (dict). Out: dict."""
        name = entry["name"].get().strip()
        if not name:
            raise ValueError("Product name cannot be empty.")
        price = float(entry["price"].get().strip())
        if price < 0:
            raise ValueError("Product price must be >= 0.")
        cat_label = entry["category"].get()
        cat_id = self.cat_label_to_id.get(cat_label)
        if cat_id is None and cat_label == "Generale":
            existing = [c for c in self.dc.get_table_dicts("categories") if str(c["cat_name"]).strip().lower() == "generale"]
            if existing:
                cat_id = int(existing[0]["cat_id"])
            else:
                created = self.dc.insert_row("categories", {"cat_name": "Generale", "color": "#3B8ED0", "is_active": True})
                cat_id = int(created["cat_id"])
            self.refresh_lookups()
        if cat_id is None:
            raise ValueError("Please select a valid category.")
        return {
            "prod_name": name,
            "prod_price": round(price, 2),
            "category_id": cat_id,
            "is_active": entry["active_var"].get(),
        }


class _MenusTab(_BaseTableTab):
    """CRUD tab for menu_discounts with on-the-fly price preview and MenuRulesDialog."""

    def __init__(self, master, app):
        """Initialize Menus tab. In: master, app (App). Out: None."""
        cols = [(t("dim.col.name"), 3), (t("dim.col.discount"), 1), (t("dim.col.preview"), 2), (t("dim.col.rules"), 1), (t("dim.col.active"), 1), ("", 0)]
        super().__init__(master, app, "menu_discounts", "dim.add_menu", cols)

    def build_row_widgets(self, frame: ctk.CTkFrame, row_data: dict | None) -> dict:
        """Create row widgets for a menu discount. In: frame, row_data (dict|None). Out: entry dict."""
        frame.grid_columnconfigure(0, weight=3)
        frame.grid_columnconfigure(1, weight=1)
        frame.grid_columnconfigure(2, weight=2)
        frame.grid_columnconfigure(3, weight=1)
        frame.grid_columnconfigure(4, weight=1)

        cur = self.app.project_settings.get("currency", "€")
        name_entry = ctk.CTkEntry(frame)
        if row_data:
            name_entry.insert(0, str(row_data["menu_name"]))
        name_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        name_entry.grid(row=0, column=0, sticky="ew", padx=6, pady=4)

        disc_entry = ctk.CTkEntry(frame, width=80)
        disc_entry.insert(0, f"{float(row_data['discount_amount']):.2f}" if row_data else "0.00")
        disc_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        disc_entry.grid(row=0, column=1, padx=6, pady=4)

        if row_data:
            mid = int(row_data["menu_id"])
            prices = self.dc.compute_menu_prices(mid)
            rule_count = len([r for r in self.dc.get_table_dicts("menu_rules") if int(r["menu_id"]) == mid])
            preview_text = f"{cur} {prices['base_price']:.2f} → {cur} {prices['final_price']:.2f}"
        else:
            mid = None
            rule_count = 0
            preview_text = "—"

        preview_lbl = ctk.CTkLabel(frame, text=preview_text, font=("Segoe UI", 12))
        preview_lbl.grid(row=0, column=2, padx=6, pady=4)

        rules_btn = ctk.CTkButton(
            frame,
            text=t("dim.edit_rules", count=rule_count),
            width=105,
            state="normal" if mid is not None else "disabled",
            command=lambda m=mid, n=name_entry: MenuRulesDialog(self, self.dc, m, n.get(), self._after_rules_saved),
        )
        rules_btn.grid(row=0, column=3, padx=6, pady=4)

        active_var = ctk.BooleanVar(value=bool(row_data["is_active"]) if row_data else True)
        ctk.CTkSwitch(frame, text="", variable=active_var, command=self.mark_dirty).grid(row=0, column=4, padx=6, pady=4)

        entry = {
            "pk": mid,
            "name": name_entry,
            "discount": disc_entry,
            "preview_label": preview_lbl,
            "active_var": active_var,
            "search_text": lambda: name_entry.get(),
        }
        ctk.CTkButton(frame, text="X", width=32, fg_color=DANGER_RED, hover_color=DANGER_RED_HOVER, command=lambda: self.remove_entry(entry)).grid(
            row=0, column=5, padx=6, pady=4
        )
        return entry

    def refresh_previews(self) -> None:
        """Update menu price previews in place (including currency) without discarding unsaved edits. In: none. Out: None."""
        cur = self.app.project_settings.get("currency", "€")
        for entry in getattr(self, "row_entries", []):
            mid = entry.get("pk")
            lbl = entry.get("preview_label")
            if mid is not None and lbl is not None:
                prices = self.dc.compute_menu_prices(int(mid))
                lbl.configure(text=f"{cur} {prices['base_price']:.2f} → {cur} {prices['final_price']:.2f}")

    def _after_rules_saved(self) -> None:
        """Refresh tab previews and notify cassa after menu rules change. In: none. Out: None."""
        self.reload()
        self.app.on_dimensions_updated()

    def extract_row(self, entry: dict) -> dict:
        """Extract menu_discounts dict from row widgets. In: entry (dict). Out: dict."""
        name = entry["name"].get().strip()
        if not name:
            raise ValueError("Menu name cannot be empty.")
        disc = float(entry["discount"].get().strip())
        if disc < 0:
            raise ValueError("Discount amount must be >= 0.")
        return {"menu_name": name, "discount_amount": round(disc, 2), "is_active": entry["active_var"].get()}


class _VouchersTab(_BaseTableTab):
    """CRUD tab for voucher_types with conditional FK selection."""

    def __init__(self, master, app):
        """Initialize Vouchers tab. In: master, app (App). Out: None."""
        cols = [
            (t("dim.col.name"), 2),
            (t("dim.col.type"), 1),
            (t("dim.col.target"), 2),
            (t("dim.col.price"), 1),
            (t("dim.col.value"), 1),
            (t("dim.col.expiration"), 1),
            (t("dim.col.template"), 2),
            (t("dim.col.active"), 1),
            ("", 0),
        ]
        super().__init__(master, app, "voucher_types", "dim.add_voucher", cols)

    def refresh_lookups(self) -> None:
        """Reload products, menus and categories lookups for conditional voucher targets. In: none. Out: None."""
        self.prod_map = {f"{p['prod_name']} (#{p['prod_id']})": int(p["prod_id"]) for p in self.dc.get_table_dicts("products")}
        self.menu_map = {f"{m['menu_name']} (#{m['menu_id']})": int(m["menu_id"]) for m in self.dc.get_table_dicts("menu_discounts")}
        self.cat_map = {f"{c['cat_name']} (#{c['cat_id']})": int(c["cat_id"]) for c in self.dc.get_table_dicts("categories")}

    def _target_options_for(self, vtype: str) -> list[str]:
        """Return target dropdown values for a voucher_type. In: vtype (str). Out: list[str]."""
        if vtype == "product":
            return list(self.prod_map.keys()) or ["—"]
        if vtype == "menu":
            return list(self.menu_map.keys()) or ["—"]
        if vtype == "category":
            return list(self.cat_map.keys()) or ["—"]
        return ["—"]

    def build_row_widgets(self, frame: ctk.CTkFrame, row_data: dict | None) -> dict:
        """Create row widgets for a voucher type. In: frame, row_data (dict|None). Out: entry dict."""
        for col_i, w in enumerate((2, 1, 2, 1, 1, 1, 2, 1)):
            frame.grid_columnconfigure(col_i, weight=w)

        name_entry = ctk.CTkEntry(frame)
        if row_data:
            name_entry.insert(0, str(row_data["voucher_name"]))
        name_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        name_entry.grid(row=0, column=0, sticky="ew", padx=4, pady=4)

        vtype = str(row_data["voucher_type"]) if row_data else "custom"
        target_combo = ctk.CTkComboBox(frame, values=self._target_options_for(vtype), state="readonly", command=lambda _v: self.mark_dirty())

        def on_type_change(new_type: str):
            opts = self._target_options_for(new_type)
            target_combo.configure(values=opts)
            target_combo.set(opts[0])
            self.mark_dirty()

        type_combo = ctk.CTkComboBox(frame, values=VOUCHER_TYPES, state="readonly", width=95, command=on_type_change)
        type_combo.set(vtype if vtype in VOUCHER_TYPES else "custom")
        type_combo.grid(row=0, column=1, padx=4, pady=4)

        # Resolve initial target label
        initial_target = "—"
        if row_data:
            if vtype == "product" and row_data.get("prod_id") is not None:
                inv = {v: k for k, v in self.prod_map.items()}
                initial_target = inv.get(int(row_data["prod_id"]), "—")
            elif vtype == "menu" and row_data.get("menu_id") is not None:
                inv = {v: k for k, v in self.menu_map.items()}
                initial_target = inv.get(int(row_data["menu_id"]), "—")
            elif vtype == "category" and row_data.get("category_id") is not None:
                inv = {v: k for k, v in self.cat_map.items()}
                initial_target = inv.get(int(row_data["category_id"]), "—")
        target_combo.set(initial_target)
        target_combo.grid(row=0, column=2, sticky="ew", padx=4, pady=4)

        price_entry = ctk.CTkEntry(frame, width=70)
        price_entry.insert(0, f"{float(row_data['price']):.2f}" if row_data else "5.00")
        price_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        price_entry.grid(row=0, column=3, padx=4, pady=4)

        value_entry = ctk.CTkEntry(frame, width=70)
        value_entry.insert(0, f"{float(row_data['value']):.2f}" if row_data else "5.00")
        value_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        value_entry.grid(row=0, column=4, padx=4, pady=4)

        exp_entry = ctk.CTkEntry(frame, width=95, placeholder_text="YYYY-MM-DD")
        if row_data and row_data.get("expiration_date"):
            exp_entry.insert(0, str(row_data["expiration_date"]))
        exp_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        exp_entry.grid(row=0, column=5, padx=4, pady=4)

        tpl_entry = ctk.CTkEntry(frame, width=120)
        tpl_entry.insert(0, str(row_data["printer_template"]) if row_data else "default_voucher.json")
        tpl_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        tpl_entry.grid(row=0, column=6, sticky="ew", padx=4, pady=4)

        active_var = ctk.BooleanVar(value=bool(row_data["is_active"]) if row_data else True)
        ctk.CTkSwitch(frame, text="", variable=active_var, command=self.mark_dirty).grid(row=0, column=7, padx=4, pady=4)

        entry = {
            "pk": int(row_data["voucher_id"]) if row_data else None,
            "name": name_entry,
            "type": type_combo,
            "target": target_combo,
            "price": price_entry,
            "value": value_entry,
            "exp": exp_entry,
            "template": tpl_entry,
            "desc": row_data.get("description", "") if row_data else "",
            "active_var": active_var,
            "search_text": lambda: f"{name_entry.get()} {type_combo.get()}",
        }
        ctk.CTkButton(frame, text="X", width=32, fg_color=DANGER_RED, hover_color=DANGER_RED_HOVER, command=lambda: self.remove_entry(entry)).grid(
            row=0, column=8, padx=4, pady=4
        )
        return entry

    def extract_row(self, entry: dict) -> dict:
        """Extract voucher_types dict with conditional FK validation. In: entry (dict). Out: dict."""
        name = entry["name"].get().strip()
        if not name:
            raise ValueError("Voucher name cannot be empty.")
        vtype = entry["type"].get()
        target = entry["target"].get()
        menu_id = self.menu_map.get(target) if vtype == "menu" else None
        prod_id = self.prod_map.get(target) if vtype == "product" else None
        cat_id = self.cat_map.get(target) if vtype == "category" else None
        if vtype == "product" and prod_id is None:
            raise ValueError(f"Voucher '{name}' requires a valid product.")
        if vtype == "menu" and menu_id is None:
            raise ValueError(f"Voucher '{name}' requires a valid menu.")
        if vtype == "category" and cat_id is None:
            raise ValueError(f"Voucher '{name}' requires a valid category.")
        exp_str = entry["exp"].get().strip() or None
        return {
            "voucher_name": name,
            "voucher_type": vtype,
            "menu_id": menu_id,
            "prod_id": prod_id,
            "category_id": cat_id,
            "price": round(float(entry["price"].get().strip()), 2),
            "value": round(float(entry["value"].get().strip()), 2),
            "expiration_date": exp_str,
            "description": entry["desc"],
            "is_active": entry["active_var"].get(),
            "printer_template": entry["template"].get().strip() or "default_voucher.json",
        }


class _IngredientsTab(_BaseTableTab):
    """CRUD tab for ingredients (ing_name, uom, unit_price, package_price, package_units, is_active)."""

    def __init__(self, master, app):
        """Initialize Ingredients tab. In: master, app (App). Out: None."""
        cols = [
            (t("dim.col.name"), 3),
            (t("dim.col.uom"), 1),
            (t("dim.col.pkg_price"), 1),
            (t("dim.col.pkg_units"), 1),
            (t("dim.col.unit_price"), 1),
            (t("dim.col.active"), 1),
            ("", 0),
        ]
        super().__init__(master, app, "ingredients", "dim.add_ingredient", cols)

    def build_row_widgets(self, frame: ctk.CTkFrame, row_data: dict | None) -> dict:
        """Create row widgets for an ingredient. In: frame, row_data (dict|None). Out: entry dict."""
        for col_i, w in enumerate((3, 1, 1, 1, 1, 1)):
            frame.grid_columnconfigure(col_i, weight=w)

        name_entry = ctk.CTkEntry(frame)
        if row_data:
            name_entry.insert(0, str(row_data["ing_name"]))
        name_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        name_entry.grid(row=0, column=0, sticky="ew", padx=6, pady=4)

        uom_combo = ctk.CTkComboBox(frame, values=UOM_OPTIONS, width=80, command=lambda _v: self.mark_dirty())
        uom_combo.set(str(row_data["uom"]) if row_data else "g")
        uom_combo.grid(row=0, column=1, padx=4, pady=4)

        pkg_p = ctk.CTkEntry(frame, width=80)
        if row_data and row_data.get("package_price") is not None:
            pkg_p.insert(0, str(row_data["package_price"]))
        pkg_p.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        pkg_p.grid(row=0, column=2, padx=4, pady=4)

        pkg_u = ctk.CTkEntry(frame, width=80)
        if row_data and row_data.get("package_units") is not None:
            pkg_u.insert(0, str(row_data["package_units"]))
        pkg_u.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        pkg_u.grid(row=0, column=3, padx=4, pady=4)

        unit_p = ctk.CTkEntry(frame, width=80)
        if row_data and row_data.get("unit_price") is not None:
            unit_p.insert(0, str(row_data["unit_price"]))
        unit_p.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        unit_p.grid(row=0, column=4, padx=4, pady=4)

        active_var = ctk.BooleanVar(value=bool(row_data["is_active"]) if row_data else True)
        ctk.CTkSwitch(frame, text="", variable=active_var, command=self.mark_dirty).grid(row=0, column=5, padx=4, pady=4)

        entry = {
            "pk": int(row_data["ing_id"]) if row_data else None,
            "name": name_entry,
            "uom": uom_combo,
            "pkg_price": pkg_p,
            "pkg_units": pkg_u,
            "unit_price": unit_p,
            "active_var": active_var,
            "search_text": lambda: f"{name_entry.get()} {uom_combo.get()}",
        }
        ctk.CTkButton(frame, text="X", width=32, fg_color=DANGER_RED, hover_color=DANGER_RED_HOVER, command=lambda: self.remove_entry(entry)).grid(
            row=0, column=6, padx=4, pady=4
        )
        return entry

    def extract_row(self, entry: dict) -> dict:
        """Extract ingredient dict, auto-computing unit_price from package fields when omitted. In: entry (dict). Out: dict."""
        name = entry["name"].get().strip()
        if not name:
            raise ValueError("Ingredient name cannot be empty.")
        pp = float(entry["pkg_price"].get().strip()) if entry["pkg_price"].get().strip() else None
        pu = float(entry["pkg_units"].get().strip()) if entry["pkg_units"].get().strip() else None
        up = float(entry["unit_price"].get().strip()) if entry["unit_price"].get().strip() else None
        if up is None and pp is not None and pu:
            up = round(pp / pu, 6)
        return {
            "ing_name": name,
            "uom": entry["uom"].get().strip() or "g",
            "unit_price": up,
            "package_price": round(pp, 2) if pp is not None else None,
            "package_units": pu,
            "is_active": entry["active_var"].get(),
        }


class _RecipesTab(_BaseTableTab):
    """CRUD tab for 1-to-1 recipes with estimated cost and RecipeIngredientsDialog."""

    def __init__(self, master, app):
        """Initialize Recipes tab. In: master, app (App). Out: None."""
        cols = [(t("dim.col.product"), 3), (t("dim.col.prod_qty"), 1), (t("dim.col.cost"), 1), (t("dim.col.ingredient"), 2), (t("dim.col.active"), 1), ("", 0)]
        super().__init__(master, app, "recipes", "dim.add_recipe", cols)

    def refresh_lookups(self) -> None:
        """Reload product names for recipe dropdowns. In: none. Out: None."""
        prods = self.dc.get_table_dicts("products")
        self.prod_label_to_id = {f"{p['prod_name']} (#{p['prod_id']})": int(p["prod_id"]) for p in prods}
        self.prod_id_to_label = {v: k for k, v in self.prod_label_to_id.items()}

    def can_add_row(self) -> bool:
        """Ensure at least one product exists before adding a recipe. In: none. Out: bool."""
        if not self.prod_label_to_id:
            CTkMessagebox(title=t("common.warning"), message=t("dim.empty_products"), icon="warning")
            return False
        return True

    def build_row_widgets(self, frame: ctk.CTkFrame, row_data: dict | None) -> dict:
        """Create row widgets for a recipe. In: frame, row_data (dict|None). Out: entry dict."""
        for col_i, w in enumerate((3, 1, 1, 2, 1)):
            frame.grid_columnconfigure(col_i, weight=w)

        cur = self.app.project_settings.get("currency", "€")
        labels = list(self.prod_label_to_id.keys())
        prod_combo = ctk.CTkComboBox(frame, values=labels, state="readonly", command=lambda _v: self.mark_dirty())
        prod_combo.set(self.prod_id_to_label.get(int(row_data["prod_id"]), labels[0]) if row_data else labels[0])
        prod_combo.grid(row=0, column=0, sticky="ew", padx=6, pady=4)

        qty_entry = ctk.CTkEntry(frame, width=70)
        qty_entry.insert(0, str(row_data["prod_qty"]) if row_data else "1")
        qty_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        qty_entry.grid(row=0, column=1, padx=6, pady=4)

        if row_data:
            rid = int(row_data["recipe_id"])
            cost = compute_recipe_cost(
                rid,
                self.dc.database["ingredients_recipes"],
                self.dc.database["ingredients"],
                self.dc.database["uom_conversions"],
            )
            line_count = len([r for r in self.dc.get_table_dicts("ingredients_recipes") if int(r["recipe_id"]) == rid])
            cost_text = f"{cur} {cost:.2f}"
        else:
            rid = None
            line_count = 0
            cost_text = "—"

        cost_lbl = ctk.CTkLabel(frame, text=cost_text)
        cost_lbl.grid(row=0, column=2, padx=6, pady=4)
        ctk.CTkButton(
            frame,
            text=t("dim.edit_ingredients", count=line_count),
            width=125,
            state="normal" if rid is not None else "disabled",
            command=lambda r=rid, c=prod_combo: RecipeIngredientsDialog(self, self.dc, r, c.get(), cur, self.reload),
        ).grid(row=0, column=3, padx=6, pady=4)

        active_var = ctk.BooleanVar(value=bool(row_data["is_active"]) if row_data else True)
        ctk.CTkSwitch(frame, text="", variable=active_var, command=self.mark_dirty).grid(row=0, column=4, padx=6, pady=4)

        entry = {
            "pk": rid,
            "prod": prod_combo,
            "qty": qty_entry,
            "cost_label": cost_lbl,
            "active_var": active_var,
            "search_text": lambda: prod_combo.get(),
        }
        ctk.CTkButton(frame, text="X", width=32, fg_color=DANGER_RED, hover_color=DANGER_RED_HOVER, command=lambda: self.remove_entry(entry)).grid(
            row=0, column=5, padx=6, pady=4
        )
        return entry

    def refresh_previews(self) -> None:
        """Update recipe cost previews in place (including currency) without discarding unsaved edits. In: none. Out: None."""
        cur = self.app.project_settings.get("currency", "€")
        for entry in getattr(self, "row_entries", []):
            rid = entry.get("pk")
            lbl = entry.get("cost_label")
            if rid is not None and lbl is not None:
                cost = compute_recipe_cost(
                    int(rid),
                    self.dc.database["ingredients_recipes"],
                    self.dc.database["ingredients"],
                    self.dc.database["uom_conversions"],
                )
                lbl.configure(text=f"{cur} {cost:.2f}")

    def extract_row(self, entry: dict) -> dict:
        """Extract recipe dict from row widgets. In: entry (dict). Out: dict."""
        qty = int(entry["qty"].get().strip())
        if qty < 1:
            raise ValueError("Recipe servings must be >= 1.")
        return {
            "prod_id": self.prod_label_to_id[entry["prod"].get()],
            "prod_qty": qty,
            "is_active": entry["active_var"].get(),
        }


class _ExpensesTab(_BaseTableTab):
    """CRUD tab for expenses."""

    def __init__(self, master, app):
        """Initialize Expenses sub-tab. In: master, app (App). Out: None."""
        cols = [(t("dim.col.date"), 1), (t("dim.col.amount"), 1), (t("dim.col.owner"), 1), (t("dim.col.description"), 3), ("", 0)]
        super().__init__(master, app, "expenses", "dim.add_expense", cols, has_active=False)

    def build_row_widgets(self, frame: ctk.CTkFrame, row_data: dict | None) -> dict:
        """Create row widgets for an expense. In: frame, row_data (dict|None). Out: entry dict."""
        for col_i, w in enumerate((1, 1, 1, 3)):
            frame.grid_columnconfigure(col_i, weight=w)

        date_entry = ctk.CTkEntry(frame, width=100)
        date_entry.insert(0, str(row_data["expense_date"]) if row_data else date.today().isoformat())
        date_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        date_entry.grid(row=0, column=0, padx=4, pady=4)

        amt_entry = ctk.CTkEntry(frame, width=85)
        amt_entry.insert(0, f"{float(row_data['expense_amount']):.2f}" if row_data else "0.00")
        amt_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        amt_entry.grid(row=0, column=1, padx=4, pady=4)

        owner_entry = ctk.CTkEntry(frame, width=110)
        if row_data and row_data.get("owner"):
            owner_entry.insert(0, str(row_data["owner"]))
        owner_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        owner_entry.grid(row=0, column=2, sticky="ew", padx=4, pady=4)

        desc_entry = ctk.CTkEntry(frame)
        if row_data and row_data.get("description"):
            desc_entry.insert(0, str(row_data["description"]))
        desc_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        desc_entry.grid(row=0, column=3, sticky="ew", padx=4, pady=4)

        entry = {
            "pk": int(row_data["expense_id"]) if row_data else None,
            "date": date_entry,
            "amount": amt_entry,
            "owner": owner_entry,
            "desc": desc_entry,
            "active_var": None,
            "search_text": lambda: f"{owner_entry.get()} {desc_entry.get()} {date_entry.get()}",
        }
        ctk.CTkButton(frame, text="X", width=32, fg_color=DANGER_RED, hover_color=DANGER_RED_HOVER, command=lambda: self.remove_entry(entry)).grid(
            row=0, column=4, padx=4, pady=4
        )
        return entry

    def extract_row(self, entry: dict) -> dict:
        """Extract expense dict from row widgets. In: entry (dict). Out: dict."""
        return {
            "expense_date": entry["date"].get().strip(),
            "expense_amount": round(float(entry["amount"].get().strip()), 2),
            "owner": entry["owner"].get().strip(),
            "description": entry["desc"].get().strip(),
        }


class _InventoryTab(_BaseTableTab):
    """CRUD tab for ingredients_inventory (with nullable expense_id for stock counts)."""

    def __init__(self, master, app):
        """Initialize Inventory sub-tab. In: master, app (App). Out: None."""
        cols = [
            (t("dim.col.ingredient"), 2),
            (t("dim.col.qty"), 1),
            (t("dim.col.uom"), 1),
            (t("dim.col.expense"), 2),
            (t("dim.col.date"), 1),
            (t("dim.col.time"), 1),
            (t("dim.col.active"), 1),
            ("", 0),
        ]
        super().__init__(master, app, "ingredients_inventory", "dim.add_inventory", cols)

    def refresh_lookups(self) -> None:
        """Reload ingredient and expense lookup options. In: none. Out: None."""
        ings = self.dc.get_table_dicts("ingredients")
        self.ing_map = {f"{i['ing_name']} (#{i['ing_id']})": int(i["ing_id"]) for i in ings}
        self.ing_id_to_label = {v: k for k, v in self.ing_map.items()}
        exps = self.dc.get_table_dicts("expenses")
        self.exp_map = {t("common.none"): None}
        for e in exps:
            self.exp_map[f"#{e['expense_id']} {e['expense_date']} ({e['expense_amount']})"] = int(e["expense_id"])
        self.exp_id_to_label = {v: k for k, v in self.exp_map.items()}

    def can_add_row(self) -> bool:
        """Ensure at least one ingredient exists before adding inventory. In: none. Out: bool."""
        if not self.ing_map:
            CTkMessagebox(title=t("common.warning"), message=t("dim.empty_ingredients"), icon="warning")
            return False
        return True

    def build_row_widgets(self, frame: ctk.CTkFrame, row_data: dict | None) -> dict:
        """Create row widgets for an inventory record. In: frame, row_data (dict|None). Out: entry dict."""
        for col_i, w in enumerate((2, 1, 1, 2, 1, 1, 1)):
            frame.grid_columnconfigure(col_i, weight=w)

        ing_labels = list(self.ing_map.keys())
        ing_combo = ctk.CTkComboBox(frame, values=ing_labels, state="readonly", command=lambda _v: self.mark_dirty())
        ing_combo.set(self.ing_id_to_label.get(int(row_data["ing_id"]), ing_labels[0]) if row_data else ing_labels[0])
        ing_combo.grid(row=0, column=0, sticky="ew", padx=4, pady=4)

        qty_entry = ctk.CTkEntry(frame, width=70)
        qty_entry.insert(0, str(row_data["ing_qty"]) if row_data else "1.0")
        qty_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        qty_entry.grid(row=0, column=1, padx=4, pady=4)

        uom_combo = ctk.CTkComboBox(frame, values=UOM_OPTIONS, width=75, command=lambda _v: self.mark_dirty())
        uom_combo.set(str(row_data.get("ing_uom") or "kg") if row_data else "kg")
        uom_combo.grid(row=0, column=2, padx=4, pady=4)

        exp_labels = list(self.exp_map.keys())
        exp_combo = ctk.CTkComboBox(frame, values=exp_labels, state="readonly", command=lambda _v: self.mark_dirty())
        exp_val = row_data.get("expense_id") if row_data else None
        exp_combo.set(self.exp_id_to_label.get(int(exp_val), t("common.none")) if exp_val is not None else t("common.none"))
        exp_combo.grid(row=0, column=3, sticky="ew", padx=4, pady=4)

        d_entry = ctk.CTkEntry(frame, width=95)
        d_entry.insert(0, str(row_data["measurement_record_date"]) if row_data else date.today().isoformat())
        d_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        d_entry.grid(row=0, column=4, padx=4, pady=4)

        t_entry = ctk.CTkEntry(frame, width=75)
        t_entry.insert(0, str(row_data["measurement_record_time"]) if row_data and row_data.get("measurement_record_time") else datetime.now().strftime("%H:%M:%S"))
        t_entry.bind("<KeyRelease>", lambda _e: self.mark_dirty())
        t_entry.grid(row=0, column=5, padx=4, pady=4)

        active_var = ctk.BooleanVar(value=bool(row_data["is_active"]) if row_data else True)
        ctk.CTkSwitch(frame, text="", variable=active_var, command=self.mark_dirty).grid(row=0, column=6, padx=4, pady=4)

        entry = {
            "pk": int(row_data["item_id"]) if row_data else None,
            "ing": ing_combo,
            "qty": qty_entry,
            "uom": uom_combo,
            "exp": exp_combo,
            "date": d_entry,
            "time": t_entry,
            "active_var": active_var,
            "search_text": lambda: f"{ing_combo.get()} {d_entry.get()}",
        }
        ctk.CTkButton(frame, text="X", width=32, fg_color=DANGER_RED, hover_color=DANGER_RED_HOVER, command=lambda: self.remove_entry(entry)).grid(
            row=0, column=7, padx=4, pady=4
        )
        return entry

    def extract_row(self, entry: dict) -> dict:
        """Extract ingredients_inventory dict from row widgets. In: entry (dict). Out: dict."""
        return {
            "expense_id": self.exp_map[entry["exp"].get()],
            "ing_id": self.ing_map[entry["ing"].get()],
            "ing_qty": float(entry["qty"].get().strip()),
            "ing_uom": entry["uom"].get().strip() or "kg",
            "measurement_record_date": entry["date"].get().strip(),
            "measurement_record_time": entry["time"].get().strip() or None,
            "is_active": entry["active_var"].get(),
        }


class DimensionsScreen(ctk.CTkFrame):
    """Module 4 screen hosting all 7 dimension tabs (4a Sales + 4b Food & Cost)."""

    def __init__(self, master, app):
        """Build the Dimension Settings screen. In: master, app (App). Out: None."""
        super().__init__(master)
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.build_header()
        self.build_tabs()

    def build_header(self) -> None:
        """Build screen title and subtitle. In: none. Out: None."""
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        ctk.CTkLabel(hdr, text=t("dim.title"), font=("Segoe UI", 18, "bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(hdr, text=t("dim.subtitle"), font=("Segoe UI", 12), text_color=("gray35", "gray70")).grid(
            row=1, column=0, sticky="w"
        )

    def build_tabs(self) -> None:
        """Build the 7 dimension tabs inside a CTkTabview. In: none. Out: None."""
        self.tabview = ctk.CTkTabview(self, corner_radius=8)
        self.tabview.grid(row=1, column=0, sticky="nsew", padx=12, pady=(4, 12))

        tab_defs = [
            ("dim.tab.categories", _CategoriesTab),
            ("dim.tab.products", _ProductsTab),
            ("dim.tab.menus", _MenusTab),
            ("dim.tab.vouchers", _VouchersTab),
            ("dim.tab.ingredients", _IngredientsTab),
            ("dim.tab.recipes", _RecipesTab),
        ]
        self.tabs: dict[str, _BaseTableTab] = {}
        for key, cls in tab_defs:
            label = t(key)
            tab = self.tabview.add(label)
            tab.grid_columnconfigure(0, weight=1)
            tab.grid_rowconfigure(0, weight=1)
            widget = cls(tab, self.app)
            widget.grid(row=0, column=0, sticky="nsew")
            self.tabs[key] = widget

        # Combined Costs tab (Expenses + Ingredients Inventory)
        costs_tab = self.tabview.add(t("dim.tab.costs"))
        costs_tab.grid_columnconfigure(0, weight=1)
        costs_tab.grid_rowconfigure(1, weight=1)
        costs_tab.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(costs_tab, text=t("dim.expenses_section"), font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, sticky="w", padx=8, pady=(4, 0)
        )
        self.expenses_tab = _ExpensesTab(costs_tab, self.app)
        self.expenses_tab.grid(row=1, column=0, sticky="nsew")

        ctk.CTkLabel(costs_tab, text=t("dim.inventory_section"), font=("Segoe UI", 14, "bold")).grid(
            row=2, column=0, sticky="w", padx=8, pady=(6, 0)
        )
        self.inventory_tab = _InventoryTab(costs_tab, self.app)
        self.inventory_tab.grid(row=3, column=0, sticky="nsew")

    def refresh_tabs(self) -> None:
        """Refresh lookups (and reload clean tabs, or update previews on dirty tabs) across all dimension tabs after a save. In: none. Out: None."""
        all_tabs = [*self.tabs.values(), self.expenses_tab, self.inventory_tab]
        for tab in all_tabs:
            if not tab.dirty:
                tab.reload()
            else:
                tab.refresh_lookups()
                if hasattr(tab, "refresh_previews"):
                    tab.refresh_previews()

    def refresh_currency(self) -> None:
        """Update currency symbols across Dimensioni previews without discarding unsaved edits. In: none. Out: None."""
        self.refresh_tabs()
