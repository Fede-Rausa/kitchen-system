# FLOW: save_button -> on_save_click -> ProjectSettings.update + app.apply_settings -> status_label

import customtkinter as ctk
from CTkMessagebox import CTkMessagebox
from ks.datacenter.ks_general_settings import (
    SUPPORTED_CURRENCIES,
    VALID_COLOR_THEMES,
    is_printing_available,
    list_available_printers,
    list_receipt_templates,
)
from ks.i18n.translator import get_language, t

PRIMARY_GREEN = "#2E7D32"
PRIMARY_GREEN_HOVER = "#1B5E20"


class GeneralSettingsScreen(ctk.CTkFrame):
    """Screen for editing per-project settings.json and global UI language."""

    def __init__(self, master, app):
        """Build the General Settings screen. In: master (widget), app (App). Out: None."""
        super().__init__(master)
        self.app = app
        self.padding_x = 12
        self.padding_y = 6

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.build_header()
        self.build_form()
        self.build_footer()

    def build_header(self) -> None:
        """Build screen title and helper subtitle. In: none. Out: None."""
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=self.padding_x, pady=(12, 4))
        ctk.CTkLabel(header, text=t("settings.title"), font=("Segoe UI", 18, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        ctk.CTkLabel(
            header,
            text=t("settings.subtitle"),
            font=("Segoe UI", 12),
            text_color=("gray35", "gray70"),
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

    def build_form(self) -> None:
        """Build settings form controls populated from ProjectSettings and app_config. In: none. Out: None."""
        card = ctk.CTkFrame(self, corner_radius=8)
        card.grid(row=1, column=0, sticky="nsew", padx=self.padding_x, pady=self.padding_y)
        card.grid_columnconfigure(1, weight=1)

        settings = self.app.project_settings
        row = 0

        # Language (global app_config)
        ctk.CTkLabel(card, text=t("settings.language"), font=("Segoe UI", 13)).grid(
            row=row, column=0, sticky="w", padx=16, pady=10
        )
        self.lang_seg = ctk.CTkSegmentedButton(card, values=["IT", "EN"], width=120)
        self.lang_seg.set(get_language().upper())
        self.lang_seg.grid(row=row, column=1, sticky="w", padx=16, pady=10)

        # Printer
        row += 1
        ctk.CTkLabel(card, text=t("settings.printer"), font=("Segoe UI", 13)).grid(
            row=row, column=0, sticky="w", padx=16, pady=10
        )
        printers = [t("common.none"), *list_available_printers()]
        self.printer_combo = ctk.CTkComboBox(card, values=printers, state="readonly", width=260)
        saved_printer = settings.get("printer_name")
        self.printer_combo.set(saved_printer if saved_printer in printers else printers[0])
        self.printer_combo.grid(row=row, column=1, sticky="w", padx=16, pady=10)

        if not is_printing_available():
            row += 1
            ctk.CTkLabel(
                card,
                text=t("settings.printer_unavailable"),
                font=("Segoe UI", 11),
                text_color=("gray40", "gray65"),
            ).grid(row=row, column=1, sticky="w", padx=16, pady=(0, 6))

        # Receipt copies
        row += 1
        ctk.CTkLabel(card, text=t("settings.receipt_copies"), font=("Segoe UI", 13)).grid(
            row=row, column=0, sticky="w", padx=16, pady=10
        )
        self.copies_entry = ctk.CTkEntry(card, width=90)
        self.copies_entry.insert(0, str(settings.get("receipt_copies", 1)))
        self.copies_entry.grid(row=row, column=1, sticky="w", padx=16, pady=10)

        # Receipt template
        row += 1
        ctk.CTkLabel(card, text=t("settings.receipt_template"), font=("Segoe UI", 13)).grid(
            row=row, column=0, sticky="w", padx=16, pady=10
        )
        tpls = list_receipt_templates(self.app.active_project_dir)
        saved_tpl = settings.get("receipt_template", "default_receipt.json")
        if saved_tpl not in tpls:
            tpls = [saved_tpl, *tpls]
        self.receipt_tpl_combo = ctk.CTkComboBox(card, values=tpls, state="readonly", width=260)
        self.receipt_tpl_combo.set(saved_tpl)
        self.receipt_tpl_combo.grid(row=row, column=1, sticky="w", padx=16, pady=10)

        # Currency
        row += 1
        ctk.CTkLabel(card, text=t("settings.currency"), font=("Segoe UI", 13)).grid(
            row=row, column=0, sticky="w", padx=16, pady=10
        )
        self.currency_combo = ctk.CTkComboBox(card, values=list(SUPPORTED_CURRENCIES), state="readonly", width=120)
        self.currency_combo.set(settings.get("currency", "€"))
        self.currency_combo.grid(row=row, column=1, sticky="w", padx=16, pady=10)

        # CSV separator (read-only informational)
        row += 1
        ctk.CTkLabel(card, text=t("settings.csv_separator"), font=("Segoe UI", 13)).grid(
            row=row, column=0, sticky="w", padx=16, pady=10
        )
        sep_display = "TAB" if settings.get("csv_separator") == "\t" else settings.get("csv_separator", ";")
        ctk.CTkLabel(card, text=sep_display, font=("Segoe UI", 13, "bold")).grid(
            row=row, column=1, sticky="w", padx=16, pady=10
        )

        # Appearance mode
        row += 1
        ctk.CTkLabel(card, text=t("settings.appearance"), font=("Segoe UI", 13)).grid(
            row=row, column=0, sticky="w", padx=16, pady=10
        )
        self._mode_map = {
            t("settings.appearance.dark"): "dark",
            t("settings.appearance.light"): "light",
        }
        inv_mode = {v: k for k, v in self._mode_map.items()}
        self.appearance_combo = ctk.CTkComboBox(card, values=list(self._mode_map.keys()), state="readonly", width=160)
        self.appearance_combo.set(inv_mode.get(settings.get("appearance_mode", "dark"), list(self._mode_map.keys())[0]))
        self.appearance_combo.grid(row=row, column=1, sticky="w", padx=16, pady=10)

        # Color theme
        row += 1
        ctk.CTkLabel(card, text=t("settings.color_theme"), font=("Segoe UI", 13)).grid(
            row=row, column=0, sticky="w", padx=16, pady=10
        )
        self.theme_combo = ctk.CTkComboBox(card, values=list(VALID_COLOR_THEMES), state="readonly", width=160)
        self.theme_combo.set(settings.get("color_theme", "blue"))
        self.theme_combo.grid(row=row, column=1, sticky="w", padx=16, pady=10)

        # SQL editor max rows
        row += 1
        ctk.CTkLabel(card, text=t("settings.sql_max_rows"), font=("Segoe UI", 13)).grid(
            row=row, column=0, sticky="w", padx=16, pady=10
        )
        self.sql_max_rows_entry = ctk.CTkEntry(card, width=90)
        self.sql_max_rows_entry.insert(0, str(settings.get("sql_max_rows", 100)))
        self.sql_max_rows_entry.grid(row=row, column=1, sticky="w", padx=16, pady=10)

    def build_footer(self) -> None:
        """Build Save button and non-blocking status label. In: none. Out: None."""
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=2, column=0, sticky="ew", padx=self.padding_x, pady=(6, 12))
        footer.grid_columnconfigure(0, weight=1)

        self.status_var = ctk.StringVar(value="")
        ctk.CTkLabel(
            footer,
            textvariable=self.status_var,
            anchor="w",
            font=("Segoe UI", 11),
            text_color=("gray35", "gray70"),
        ).grid(row=0, column=0, sticky="ew")

        ctk.CTkButton(
            footer,
            text=t("settings.save"),
            height=38,
            width=180,
            font=("Segoe UI", 13, "bold"),
            fg_color=PRIMARY_GREEN,
            hover_color=PRIMARY_GREEN_HOVER,
            command=self.on_save_click,
        ).grid(row=0, column=1, sticky="e")

    def on_save_click(self) -> None:
        """Validate form values, persist settings and apply appearance/language changes. In: none. Out: None."""
        try:
            copies = int(self.copies_entry.get().strip())
            if copies < 1:
                raise ValueError
        except ValueError:
            CTkMessagebox(title=t("common.warning"), message=t("settings.status.invalid_copies"), icon="warning")
            return

        try:
            sql_max_rows = int(self.sql_max_rows_entry.get().strip())
            if sql_max_rows < 1:
                raise ValueError
        except ValueError:
            CTkMessagebox(title=t("common.warning"), message=t("settings.status.invalid_sql_max_rows"), icon="warning")
            return

        selected_printer = self.printer_combo.get()
        printer_val = None if selected_printer == t("common.none") else selected_printer
        mode_val = self._mode_map.get(self.appearance_combo.get(), "dark")
        theme_val = self.theme_combo.get()
        new_lang = self.lang_seg.get().lower()

        old_theme = self.app.project_settings.get("color_theme", "blue")
        old_lang = get_language()
        old_currency = self.app.project_settings.get("currency", "€")
        new_currency = self.currency_combo.get()

        self.app.project_settings.update(
            {
                "printer_name": printer_val,
                "receipt_copies": copies,
                "receipt_template": self.receipt_tpl_combo.get(),
                "currency": new_currency,
                "appearance_mode": mode_val,
                "color_theme": theme_val,
                "sql_max_rows": sql_max_rows,
            }
        )
        self.status_var.set(t("settings.status.saved"))

        if new_lang != old_lang or theme_val != old_theme:
            # Clear old widgets before switching appearance mode so CTk does not repaint widgets about to be destroyed
            self.app.clear_workspace()
            ctk.set_appearance_mode(mode_val)
            if theme_val != old_theme:
                ctk.set_default_color_theme(theme_val)
            if new_lang != old_lang:
                self.app.set_language(new_lang, stay_on="settings")
            else:
                self.app.build_project_workspace(initial_screen="settings")
        else:
            ctk.set_appearance_mode(mode_val)
            if new_currency != old_currency:
                self.app.on_currency_updated()

    def refresh_receipt_templates(self) -> None:
        """Refresh the receipt template dropdown when returning to General Settings. In: none. Out: None."""
        tpls = list_receipt_templates(self.app.active_project_dir)
        current = self.receipt_tpl_combo.get() or self.app.project_settings.get("receipt_template", "default_receipt.json")
        if current not in tpls:
            tpls = [current, *tpls]
        self.receipt_tpl_combo.configure(values=tpls)
        self.receipt_tpl_combo.set(current)
