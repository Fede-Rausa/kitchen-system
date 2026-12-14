# FLOW: template_select -> load_template -> edit/reorder blocks -> on_save_click -> printer_engine.save_template
# FLOW: test_print_btn -> on_test_print_click -> printer_engine.print_template_document

from pathlib import Path
import customtkinter as ctk
from CTkMessagebox import CTkMessagebox
from ks.datacenter.printer_engine import (
    SUPPORTED_BOX_TYPES,
    default_receipt_template,
    default_voucher_template,
    load_template,
    print_template_document,
    safe_resolve_template_path,
    save_template,
)
from ks.i18n.translator import t

PRIMARY_GREEN = "#2E7D32"
PRIMARY_GREEN_HOVER = "#1B5E20"
DANGER_RED = "#C62828"
DANGER_RED_HOVER = "#8E0000"


class PrinterEditorScreen(ctk.CTkFrame):
    """Module 6b screen for creating, editing, reordering and test-printing JSON templates."""

    def __init__(self, master, app):
        """Initialize the Printer Editor screen. In: master, app (App). Out: None."""
        super().__init__(master)
        self.app = app
        self.current_kind = "receipts"
        self.current_filename: str | None = None
        self.block_widgets: list[dict] = []

        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.build_header()
        self.build_sidebar()
        self.build_editor_area()
        self.build_status_bar()
        self.refresh_template_list()

    def _active_folder(self) -> Path:
        """Return the active template directory for receipts or vouchers. In: none. Out: Path."""
        sub = "receipts_templates" if self.current_kind == "receipts" else "voucher_templates"
        folder = self.app.active_project_dir / "json" / sub
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def build_header(self) -> None:
        """Build screen title and subtitle. In: none. Out: None."""
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=(10, 4))
        ctk.CTkLabel(hdr, text=t("printer.title"), font=("Segoe UI", 18, "bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(hdr, text=t("printer.subtitle"), font=("Segoe UI", 12), text_color=("gray35", "gray70")).grid(
            row=1, column=0, sticky="w"
        )

    def build_sidebar(self) -> None:
        """Build left sidebar with template category switcher, file list and New/Duplicate/Delete buttons. In: none. Out: None."""
        left = ctk.CTkFrame(self, corner_radius=8)
        left.grid(row=1, column=0, sticky="nsew", padx=(12, 6), pady=6)
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=1)

        self.kind_switch = ctk.CTkSegmentedButton(
            left,
            values=[t("printer.kind.receipts"), t("printer.kind.vouchers")],
            command=self.on_kind_change,
            height=34,
        )
        self.kind_switch.set(t("printer.kind.receipts"))
        self.kind_switch.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 6))

        self.tpl_list_scroll = ctk.CTkScrollableFrame(left, corner_radius=6, width=210)
        self.tpl_list_scroll.grid(row=1, column=0, sticky="nsew", padx=10, pady=4)
        self.tpl_list_scroll.grid_columnconfigure(0, weight=1)

        btns = ctk.CTkFrame(left, fg_color="transparent")
        btns.grid(row=2, column=0, sticky="ew", padx=10, pady=(6, 10))
        btns.grid_columnconfigure((0, 1, 2), weight=1)

        ctk.CTkButton(btns, text=t("printer.new_tpl"), command=self.on_new_template).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ctk.CTkButton(btns, text=t("printer.dup_tpl"), command=self.on_duplicate_template).grid(row=0, column=1, sticky="ew", padx=2)
        ctk.CTkButton(
            btns,
            text=t("printer.del_tpl"),
            fg_color=DANGER_RED,
            hover_color=DANGER_RED_HOVER,
            command=self.on_delete_template,
        ).grid(row=0, column=2, sticky="ew", padx=(4, 0))

    def build_editor_area(self) -> None:
        """Build right area with block list editor, Add Block, Test Print and Save buttons. In: none. Out: None."""
        right = ctk.CTkFrame(self, corner_radius=8)
        right.grid(row=1, column=1, sticky="nsew", padx=(6, 12), pady=6)
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(right, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 4))
        top.grid_columnconfigure(1, weight=1)

        self.active_tpl_var = ctk.StringVar(value="—")
        ctk.CTkLabel(top, textvariable=self.active_tpl_var, font=("Segoe UI", 14, "bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(top, text=t("printer.add_block"), width=130, command=lambda: self._add_block_card({"boxType": "textBox", "text": ""})).grid(
            row=0, column=2, sticky="e"
        )

        self.blocks_scroll = ctk.CTkScrollableFrame(right, corner_radius=6)
        self.blocks_scroll.grid(row=1, column=0, sticky="nsew", padx=10, pady=4)
        self.blocks_scroll.grid_columnconfigure(0, weight=1)

        foot = ctk.CTkFrame(right, fg_color="transparent")
        foot.grid(row=2, column=0, sticky="ew", padx=10, pady=(6, 10))
        foot.grid_columnconfigure(0, weight=1)

        ctk.CTkButton(foot, text=t("printer.test_print"), width=140, command=self.on_test_print_click).grid(
            row=0, column=1, padx=(0, 8)
        )
        ctk.CTkButton(
            foot,
            text=t("printer.save_tpl"),
            width=150,
            font=("Segoe UI", 13, "bold"),
            fg_color=PRIMARY_GREEN,
            hover_color=PRIMARY_GREEN_HOVER,
            command=self.on_save_click,
        ).grid(row=0, column=2)

    def build_status_bar(self) -> None:
        """Build bottom status bar. In: none. Out: None."""
        self.status_var = ctk.StringVar(value="")
        ctk.CTkLabel(
            self,
            textvariable=self.status_var,
            anchor="w",
            font=("Segoe UI", 11),
            text_color=("gray35", "gray70"),
        ).grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=(0, 8))

    def on_kind_change(self, value: str) -> None:
        """Switch between receipts and vouchers templates. In: value (str). Out: None."""
        self.current_kind = "receipts" if value == t("printer.kind.receipts") else "vouchers"
        self.current_filename = None
        self.refresh_template_list()

    def refresh_template_list(self) -> None:
        """Scan template directory and render clickable buttons. In: none. Out: None."""
        for child in self.tpl_list_scroll.winfo_children():
            child.destroy()

        files = sorted(p.name for p in self._active_folder().glob("*.json"))
        if not files:
            ctk.CTkLabel(self.tpl_list_scroll, text=t("printer.empty"), text_color=("gray40", "gray65"), wraplength=200).grid(
                row=0, column=0, padx=8, pady=20
            )
            self._clear_blocks()
            self.active_tpl_var.set("—")
            return

        if self.current_filename not in files:
            self.current_filename = files[0]

        for idx, fname in enumerate(files):
            is_sel = fname == self.current_filename
            btn = ctk.CTkButton(
                self.tpl_list_scroll,
                text=fname,
                anchor="w",
                height=32,
                fg_color=PRIMARY_GREEN if is_sel else ("gray82", "gray24"),
                hover_color=PRIMARY_GREEN_HOVER if is_sel else ("gray72", "gray32"),
                text_color="white" if is_sel else ("black", "white"),
                command=lambda n=fname: self.select_template(n),
            )
            btn.grid(row=idx, column=0, sticky="ew", padx=4, pady=2)

        self.select_template(self.current_filename, refresh_list=False)

    def select_template(self, filename: str, refresh_list: bool = True) -> None:
        """Load the selected JSON template into the block editor. In: filename (str), refresh_list (bool). Out: None."""
        self.current_filename = filename
        if refresh_list:
            self.refresh_template_list()
            return
        self.active_tpl_var.set(filename)
        self._clear_blocks()
        try:
            path = safe_resolve_template_path(self._active_folder(), filename)
            data = load_template(path)
            for block in data.values():
                self._add_block_card(block)
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=t("printer.unreadable", name=filename, error=str(exc)), icon="cancel")

    def _clear_blocks(self) -> None:
        """Remove all block editor cards from memory and UI. In: none. Out: None."""
        for child in self.blocks_scroll.winfo_children():
            child.destroy()
        self.block_widgets = []

    def _add_block_card(self, block: dict) -> None:
        """Append one responsive editable block card to the block editor. In: block (dict). Out: None."""
        card = ctk.CTkFrame(self.blocks_scroll, corner_radius=6, border_width=1, border_color=("gray75", "gray30"))
        card.grid_columnconfigure((1, 3), weight=1)
        card.grid_columnconfigure(4, weight=0)

        # Row 0: Block type | Font
        ctk.CTkLabel(card, text=t("printer.block.type")).grid(row=0, column=0, sticky="w", padx=6, pady=(6, 3))
        type_combo = ctk.CTkComboBox(card, values=list(SUPPORTED_BOX_TYPES), state="readonly")
        btype = block.get("boxType", "textBox")
        type_combo.set(btype if btype in SUPPORTED_BOX_TYPES else "textBox")
        type_combo.grid(row=0, column=1, sticky="ew", padx=4, pady=(6, 3))

        ctk.CTkLabel(card, text=t("printer.block.font")).grid(row=0, column=2, sticky="w", padx=(8, 4), pady=(6, 3))
        font_entry = ctk.CTkEntry(card)
        font_entry.insert(0, str(block.get("fontfamily", "Arial")))
        font_entry.grid(row=0, column=3, sticky="ew", padx=4, pady=(6, 3))

        # Row 1: Size | Weight
        ctk.CTkLabel(card, text=t("printer.block.size")).grid(row=1, column=0, sticky="w", padx=6, pady=3)
        size_entry = ctk.CTkEntry(card)
        size_entry.insert(0, str(block.get("fontsize", 18)))
        size_entry.grid(row=1, column=1, sticky="ew", padx=4, pady=3)

        ctk.CTkLabel(card, text=t("printer.block.weight")).grid(row=1, column=2, sticky="w", padx=(8, 4), pady=3)
        weight_entry = ctk.CTkEntry(card)
        weight_entry.insert(0, str(block.get("fontweight", 400)))
        weight_entry.grid(row=1, column=3, sticky="ew", padx=4, pady=3)

        # Row 2: Left margin | Top space
        ctk.CTkLabel(card, text=t("printer.block.left")).grid(row=2, column=0, sticky="w", padx=6, pady=3)
        left_entry = ctk.CTkEntry(card)
        left_entry.insert(0, str(block.get("leftspace", 40)))
        left_entry.grid(row=2, column=1, sticky="ew", padx=4, pady=3)

        ctk.CTkLabel(card, text=t("printer.block.top")).grid(row=2, column=2, sticky="w", padx=(8, 4), pady=3)
        top_entry = ctk.CTkEntry(card)
        top_entry.insert(0, str(block.get("topspace", 20)))
        top_entry.grid(row=2, column=3, sticky="ew", padx=4, pady=3)

        # Row 3: Line space
        ctk.CTkLabel(card, text=t("printer.block.line")).grid(row=3, column=0, sticky="w", padx=6, pady=3)
        line_entry = ctk.CTkEntry(card)
        line_entry.insert(0, str(block.get("linespace", 24)))
        line_entry.grid(row=3, column=1, sticky="ew", padx=4, pady=3)

        # Row 4: Prefix | Suffix
        ctk.CTkLabel(card, text=t("printer.block.prev")).grid(row=4, column=0, sticky="w", padx=6, pady=3)
        prev_entry = ctk.CTkEntry(card)
        prev_entry.insert(0, str(block.get("prev", "")))
        prev_entry.grid(row=4, column=1, sticky="ew", padx=4, pady=3)

        ctk.CTkLabel(card, text=t("printer.block.post")).grid(row=4, column=2, sticky="w", padx=(8, 4), pady=3)
        post_entry = ctk.CTkEntry(card)
        post_entry.insert(0, str(block.get("post", "")))
        post_entry.grid(row=4, column=3, sticky="ew", padx=4, pady=3)

        # Row 5: Text / ASCII
        ctk.CTkLabel(card, text=t("printer.block.text")).grid(row=5, column=0, sticky="nw", padx=6, pady=(3, 6))
        text_box = ctk.CTkTextbox(card, height=48)
        if block.get("text"):
            text_box.insert("1.0", str(block["text"]))
        text_box.grid(row=5, column=1, columnspan=3, sticky="ew", padx=4, pady=(3, 6))

        rec = {
            "card": card,
            "type": type_combo,
            "font": font_entry,
            "size": size_entry,
            "weight": weight_entry,
            "left": left_entry,
            "top": top_entry,
            "line": line_entry,
            "prev": prev_entry,
            "post": post_entry,
            "text": text_box,
        }

        ctrl = ctk.CTkFrame(card, fg_color="transparent")
        ctrl.grid(row=0, column=4, rowspan=6, sticky="ns", padx=6, pady=6)
        ctk.CTkButton(ctrl, text="↑", width=30, command=lambda r=rec: self._move_block(r, -1)).grid(row=0, column=0, pady=2)
        ctk.CTkButton(ctrl, text="↓", width=30, command=lambda r=rec: self._move_block(r, 1)).grid(row=1, column=0, pady=2)
        ctk.CTkButton(
            ctrl,
            text="X",
            width=30,
            fg_color=DANGER_RED,
            hover_color=DANGER_RED_HOVER,
            command=lambda r=rec: self._delete_block(r),
        ).grid(row=2, column=0, pady=2)

        self.block_widgets.append(rec)
        self._repack_blocks()

    def _repack_blocks(self) -> None:
        """Grid all block cards in their current list order. In: none. Out: None."""
        for idx, rec in enumerate(self.block_widgets):
            rec["card"].grid(row=idx, column=0, sticky="ew", padx=4, pady=4)

    def _move_block(self, rec: dict, delta: int) -> None:
        """Move a block up (-1) or down (+1). In: rec (dict), delta (int). Out: None."""
        idx = self.block_widgets.index(rec)
        new_idx = idx + delta
        if 0 <= new_idx < len(self.block_widgets):
            self.block_widgets[idx], self.block_widgets[new_idx] = self.block_widgets[new_idx], self.block_widgets[idx]
            self._repack_blocks()

    def _delete_block(self, rec: dict) -> None:
        """Delete a block card from the editor. In: rec (dict). Out: None."""
        rec["card"].destroy()
        self.block_widgets.remove(rec)
        self._repack_blocks()

    def collect_template_data(self) -> dict:
        """Read and validate all block cards into a template JSON dict. In: none. Out: dict."""
        result = {}
        for idx, rec in enumerate(self.block_widgets, start=1):
            btype = rec["type"].get()
            block = {
                "boxType": btype,
                "fontfamily": rec["font"].get().strip() or "Arial",
                "fontsize": int(rec["size"].get().strip() or 18),
                "fontweight": int(rec["weight"].get().strip() or 400),
                "leftspace": int(rec["left"].get().strip() or 40),
                "topspace": int(rec["top"].get().strip() or 20),
                "linespace": int(rec["line"].get().strip() or 24),
                "prev": rec["prev"].get(),
                "post": rec["post"].get(),
            }
            if btype in ("textBox", "draw_with_text_ASCII"):
                block["text"] = rec["text"].get("1.0", "end-1c")
            result[f"block_{idx}"] = block
        return result

    def on_new_template(self) -> None:
        """Create a new template file without overwriting existing templates. In: none. Out: None."""
        dialog = ctk.CTkInputDialog(text=t("printer.prompt_name"), title=t("printer.new_tpl"))
        raw = dialog.get_input()
        if not raw:
            return
        try:
            path = safe_resolve_template_path(self._active_folder(), raw)
            if path.exists():
                CTkMessagebox(title=t("common.warning"), message=t("printer.exists", name=path.name), icon="warning")
                return
            tpl = default_receipt_template() if self.current_kind == "receipts" else default_voucher_template()
            save_template(path, tpl, overwrite=False)
            self.current_filename = path.name
            self.refresh_template_list()
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def on_duplicate_template(self) -> None:
        """Duplicate the currently open template into a new file without overwriting. In: none. Out: None."""
        if not self.current_filename:
            return
        dialog = ctk.CTkInputDialog(text=t("printer.prompt_name"), title=t("printer.dup_tpl"))
        raw = dialog.get_input()
        if not raw:
            return
        try:
            path = safe_resolve_template_path(self._active_folder(), raw)
            if path.exists():
                CTkMessagebox(title=t("common.warning"), message=t("printer.exists", name=path.name), icon="warning")
                return
            data = self.collect_template_data()
            save_template(path, data, overwrite=False)
            self.current_filename = path.name
            self.refresh_template_list()
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def on_delete_template(self) -> None:
        """Delete the active template after confirmation. In: none. Out: None."""
        if not self.current_filename:
            return
        confirm = CTkMessagebox(
            title=t("common.warning"),
            message=t("printer.delete_confirm", name=self.current_filename),
            icon="warning",
            option_1=t("common.cancel"),
            option_2=t("common.delete"),
        )
        if confirm.get() != t("common.delete"):
            return
        try:
            path = safe_resolve_template_path(self._active_folder(), self.current_filename)
            if path.exists():
                path.unlink()
            self.current_filename = None
            self.refresh_template_list()
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def on_save_click(self) -> None:
        """Validate and save edits to the active template file. In: none. Out: None."""
        if not self.current_filename:
            return
        try:
            path = safe_resolve_template_path(self._active_folder(), self.current_filename)
            data = self.collect_template_data()
            save_template(path, data, overwrite=True)
            self.status_var.set(t("printer.saved", name=path.name))
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def on_test_print_click(self) -> None:
        """Print a sample preview using the active blocks without saving orders or overwriting templates. In: none. Out: None."""
        printer_name = self.app.project_settings.get("printer_name")
        if not printer_name:
            CTkMessagebox(title=t("common.warning"), message=t("printer.no_printer"), icon="warning")
            return
        try:
            data = self.collect_template_data()
            sample_ctx = {
                "invoice_id": 999,
                "currency": self.app.project_settings.get("currency", "€"),
                "customer_name": "Cliente Prova",
                "table_id": "01",
                "payment_method": t("payment.cash"),
                "base_price": 10.00,
                "total_discounts": 1.50,
                "final_price": 8.50,
                "notes": "Stampa di prova (nessun ordine salvato)",
                "products": [
                    {"name": "Margherita", "qty": 1, "unit_price": 7.50},
                    {"name": "Coca Cola 33cl", "qty": 1, "unit_price": 2.50},
                ],
                "menus": [{"name": "Menu Pizza + Bibita", "qty": 1, "unit_discount": 1.50}],
                "vouchers": [{"name": "Buono 5 Euro", "qty": 1, "amount": 5.00}],
            }
            printed = print_template_document(printer_name, data, sample_ctx, doc_name="Kitchen System Test Print")
            if not printed:
                CTkMessagebox(title=t("common.warning"), message=t("settings.printer_unavailable"), icon="warning")
                return
            self.status_var.set(t("printer.test_ok", printer=printer_name))
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")
