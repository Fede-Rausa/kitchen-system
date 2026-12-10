# FLOW: edit_rules_btn -> MenuRulesDialog -> on_save_click -> dc.replace_child_rows
# FLOW: edit_ingredients_btn -> RecipeIngredientsDialog -> on_save_click -> dc.replace_child_rows

import customtkinter as ctk
from CTkMessagebox import CTkMessagebox
from ks.datacenter.pos_logic import compute_recipe_cost
from ks.i18n.translator import t

PRIMARY_GREEN = "#2E7D32"
PRIMARY_GREEN_HOVER = "#1B5E20"
DANGER_RED = "#C62828"
DANGER_RED_HOVER = "#8E0000"
UOM_OPTIONS = ["g", "kg", "ml", "cl", "L", "pz"]


class MenuRulesDialog(ctk.CTkToplevel):
    """Modal editor for menu_rules rows belonging to one menu_discounts record."""

    def __init__(self, parent, dc, menu_id: int, menu_name: str, on_saved):
        """Build the menu rules dialog. In: parent (widget), dc (Datacenter), menu_id (int), menu_name (str), on_saved (callable). Out: None."""
        super().__init__(parent)
        self.dc = dc
        self.menu_id = int(menu_id)
        self.on_saved = on_saved
        self.row_widgets: list[dict] = []

        self.products = self.dc.get_table_dicts("products")
        self.prod_label_to_id = {f"{p['prod_name']} (#{p['prod_id']})": int(p["prod_id"]) for p in self.products}
        self.prod_id_to_label = {v: k for k, v in self.prod_label_to_id.items()}

        self.title(t("dim.rules_dialog.title", name=menu_name))
        self.geometry("520x380")
        self.grab_set()
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.build_controls()
        self.load_existing_rules()

    def build_controls(self) -> None:
        """Create top add button, scrollable rule list and bottom save bar. In: none. Out: None."""
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 6))
        ctk.CTkButton(top, text=t("dim.add_rule"), command=lambda: self.add_rule_row()).grid(row=0, column=0, sticky="w")

        self.scroll = ctk.CTkScrollableFrame(self, corner_radius=6)
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=12, pady=6)
        self.scroll.grid_columnconfigure(0, weight=1)

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=2, column=0, sticky="e", padx=12, pady=(6, 12))
        ctk.CTkButton(bottom, text=t("common.cancel"), width=90, command=self.destroy).grid(row=0, column=0, padx=(0, 8))
        ctk.CTkButton(
            bottom,
            text=t("common.save"),
            width=110,
            fg_color=PRIMARY_GREEN,
            hover_color=PRIMARY_GREEN_HOVER,
            command=self.on_save_click,
        ).grid(row=0, column=1)

    def load_existing_rules(self) -> None:
        """Populate rows from current menu_rules for this menu. In: none. Out: None."""
        rules = [r for r in self.dc.get_table_dicts("menu_rules") if int(r["menu_id"]) == self.menu_id]
        for rule in rules:
            self.add_rule_row(prod_id=int(rule["prod_id"]), qty=int(rule["qty"]))

    def add_rule_row(self, prod_id: int | None = None, qty: int = 1) -> None:
        """Append one product+qty rule row. In: prod_id (int|None), qty (int). Out: None."""
        labels = list(self.prod_label_to_id.keys())
        if not labels:
            CTkMessagebox(title=t("common.warning"), message=t("dim.empty_products"), icon="warning")
            return
        frame = ctk.CTkFrame(self.scroll)
        frame.grid(row=len(self.row_widgets), column=0, sticky="ew", padx=4, pady=3)
        frame.grid_columnconfigure(0, weight=1)

        combo = ctk.CTkComboBox(frame, values=labels, state="readonly")
        combo.set(self.prod_id_to_label.get(prod_id, labels[0]))
        combo.grid(row=0, column=0, sticky="ew", padx=(6, 6), pady=4)

        qty_entry = ctk.CTkEntry(frame, width=70)
        qty_entry.insert(0, str(qty))
        qty_entry.grid(row=0, column=1, padx=4, pady=4)

        entry_rec = {"frame": frame, "combo": combo, "qty": qty_entry}
        ctk.CTkButton(
            frame,
            text="X",
            width=32,
            fg_color=DANGER_RED,
            hover_color=DANGER_RED_HOVER,
            command=lambda r=entry_rec: self._remove_row(r),
        ).grid(row=0, column=2, padx=(4, 6), pady=4)
        self.row_widgets.append(entry_rec)

    def _remove_row(self, rec: dict) -> None:
        """Remove a rule row from the dialog. In: rec (dict). Out: None."""
        rec["frame"].destroy()
        self.row_widgets.remove(rec)

    def on_save_click(self) -> None:
        """Validate and save menu_rules via datacenter. In: none. Out: None."""
        rows = []
        seen_prods = set()
        try:
            for rec in self.row_widgets:
                pid = self.prod_label_to_id[rec["combo"].get()]
                if pid in seen_prods:
                    raise ValueError(f"Duplicate product in menu rules: {rec['combo'].get()}")
                seen_prods.add(pid)
                qty = int(rec["qty"].get().strip())
                if qty < 1:
                    raise ValueError("Quantity must be >= 1")
                rows.append({"prod_id": pid, "qty": qty})
            self.dc.replace_child_rows("menu_rules", "menu_id", self.menu_id, rows)
            self.destroy()
            self.on_saved()
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")


class RecipeIngredientsDialog(ctk.CTkToplevel):
    """Modal editor for ingredients_recipes rows belonging to one recipe."""

    def __init__(self, parent, dc, recipe_id: int, prod_name: str, currency: str, on_saved):
        """Build the recipe ingredients dialog. In: parent, dc (Datacenter), recipe_id (int), prod_name (str), currency (str), on_saved (callable). Out: None."""
        super().__init__(parent)
        self.dc = dc
        self.recipe_id = int(recipe_id)
        self.currency = currency
        self.on_saved = on_saved
        self.row_widgets: list[dict] = []

        self.ingredients = self.dc.get_table_dicts("ingredients")
        self.ing_label_to_rec = {f"{i['ing_name']} ({i['uom']})": i for i in self.ingredients}
        self.ing_id_to_label = {int(i["ing_id"]): k for k, i in self.ing_label_to_rec.items()}

        self.title(t("dim.recipe_dialog.title", name=prod_name))
        self.geometry("600x400")
        self.grab_set()
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.build_controls()
        self.load_existing_lines()

    def build_controls(self) -> None:
        """Create header controls, scrollable ingredient rows and footer. In: none. Out: None."""
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 6))
        top.grid_columnconfigure(1, weight=1)
        ctk.CTkButton(top, text=t("dim.add_ingredient"), command=lambda: self.add_line_row()).grid(row=0, column=0, sticky="w")
        cost = compute_recipe_cost(
            self.recipe_id,
            self.dc.database["ingredients_recipes"],
            self.dc.database["ingredients"],
            self.dc.database["uom_conversions"],
        )
        ctk.CTkLabel(top, text=f"{t('dim.col.cost')}: {self.currency} {cost:.2f}", font=("Segoe UI", 12, "bold")).grid(
            row=0, column=1, sticky="e"
        )

        self.scroll = ctk.CTkScrollableFrame(self, corner_radius=6)
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=12, pady=6)
        self.scroll.grid_columnconfigure(0, weight=1)

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=2, column=0, sticky="e", padx=12, pady=(6, 12))
        ctk.CTkButton(bottom, text=t("common.cancel"), width=90, command=self.destroy).grid(row=0, column=0, padx=(0, 8))
        ctk.CTkButton(
            bottom,
            text=t("common.save"),
            width=110,
            fg_color=PRIMARY_GREEN,
            hover_color=PRIMARY_GREEN_HOVER,
            command=self.on_save_click,
        ).grid(row=0, column=1)

    def load_existing_lines(self) -> None:
        """Load current ingredients_recipes rows for this recipe. In: none. Out: None."""
        lines = [r for r in self.dc.get_table_dicts("ingredients_recipes") if int(r["recipe_id"]) == self.recipe_id]
        for line in lines:
            self.add_line_row(
                ing_id=int(line["ing_id"]),
                qty=float(line["ing_qty"]),
                uom=line.get("ing_uom") or "g",
            )

    def add_line_row(self, ing_id: int | None = None, qty: float = 100.0, uom: str | None = None) -> None:
        """Append one ingredient + qty + uom row. In: ing_id (int|None), qty (float), uom (str|None). Out: None."""
        labels = list(self.ing_label_to_rec.keys())
        if not labels:
            CTkMessagebox(title=t("common.warning"), message=t("dim.empty_ingredients"), icon="warning")
            return
        frame = ctk.CTkFrame(self.scroll)
        frame.grid(row=len(self.row_widgets), column=0, sticky="ew", padx=4, pady=3)
        frame.grid_columnconfigure(0, weight=1)

        combo = ctk.CTkComboBox(frame, values=labels, state="readonly")
        initial_label = self.ing_id_to_label.get(ing_id, labels[0])
        combo.set(initial_label)
        combo.grid(row=0, column=0, sticky="ew", padx=(6, 6), pady=4)

        qty_entry = ctk.CTkEntry(frame, width=80)
        qty_entry.insert(0, str(qty))
        qty_entry.grid(row=0, column=1, padx=4, pady=4)

        default_uom = uom or self.ing_label_to_rec[initial_label]["uom"]
        uom_combo = ctk.CTkComboBox(frame, values=UOM_OPTIONS, width=80)
        uom_combo.set(default_uom)
        uom_combo.grid(row=0, column=2, padx=4, pady=4)

        entry_rec = {"frame": frame, "combo": combo, "qty": qty_entry, "uom": uom_combo}
        ctk.CTkButton(
            frame,
            text="X",
            width=32,
            fg_color=DANGER_RED,
            hover_color=DANGER_RED_HOVER,
            command=lambda r=entry_rec: self._remove_row(r),
        ).grid(row=0, column=3, padx=(4, 6), pady=4)
        self.row_widgets.append(entry_rec)

    def _remove_row(self, rec: dict) -> None:
        """Remove an ingredient line from the dialog. In: rec (dict). Out: None."""
        rec["frame"].destroy()
        self.row_widgets.remove(rec)

    def on_save_click(self) -> None:
        """Validate and save ingredients_recipes rows via datacenter. In: none. Out: None."""
        rows = []
        seen_ings = set()
        try:
            for rec in self.row_widgets:
                ing = self.ing_label_to_rec[rec["combo"].get()]
                iid = int(ing["ing_id"])
                if iid in seen_ings:
                    raise ValueError(f"Duplicate ingredient: {ing['ing_name']}")
                seen_ings.add(iid)
                qty = float(rec["qty"].get().strip())
                if qty <= 0:
                    raise ValueError("Ingredient quantity must be > 0")
                rows.append({"ing_id": iid, "ing_qty": qty, "ing_uom": rec["uom"].get().strip() or ing["uom"]})
            self.dc.replace_child_rows("ingredients_recipes", "recipe_id", self.recipe_id, rows)
            self.destroy()
            self.on_saved()
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")
