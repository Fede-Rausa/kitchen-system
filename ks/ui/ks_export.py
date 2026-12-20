# FLOW: select_tables -> on_export_excel_click -> filedialog -> exporter.export_tables_to_excel -> status_var
# FLOW: export_powerbi_button -> on_export_powerbi_click -> exporter.export_powerbi_sales_report -> status_var

from tkinter import filedialog
import customtkinter as ctk
from CTkMessagebox import CTkMessagebox
from ks.datacenter.exporter import export_tables_to_excel, list_exportable_tables
from ks.datacenter.powerbi_exporter import export_powerbi_sales_report
from ks.i18n.translator import t

PRIMARY_GREEN = "#2E7D32"
PRIMARY_GREEN_HOVER = "#1B5E20"


class ExportScreen(ctk.CTkFrame):
    """Module 8 screen: M8a Excel export (.xlsx) and M8b Power BI sales report export."""

    def __init__(self, master, app):
        """Initialize the Export screen. In: master, app (App). Out: None."""
        super().__init__(master)
        self.app = app
        self.dc = app.dc
        self.table_vars: dict[str, ctk.BooleanVar] = {}

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.build_header()
        self.build_excel_card()
        self.build_powerbi_card()
        self.build_status_bar()
        self.refresh_tables()

    def build_header(self) -> None:
        """Build screen title and subtitle. In: none. Out: None."""
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        ctk.CTkLabel(hdr, text=t("export.title"), font=("Segoe UI", 18, "bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(hdr, text=t("export.subtitle"), font=("Segoe UI", 12), text_color=("gray35", "gray70")).grid(
            row=1, column=0, sticky="w"
        )

    def build_excel_card(self) -> None:
        """Build M8a Excel export card with table checklist and export button. In: none. Out: None."""
        card = ctk.CTkFrame(self, corner_radius=8)
        card.grid(row=1, column=0, sticky="nsew", padx=12, pady=6)
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(2, weight=1)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        top.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(top, text=t("export.excel_title"), font=("Segoe UI", 14, "bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(top, text=t("export.select_all"), width=120, command=lambda: self._set_all(True)).grid(
            row=0, column=1, padx=(0, 6)
        )
        ctk.CTkButton(top, text=t("export.select_none"), width=120, command=lambda: self._set_all(False)).grid(
            row=0, column=2
        )

        ctk.CTkLabel(card, text=t("export.excel_hint"), font=("Segoe UI", 12), text_color=("gray35", "gray70")).grid(
            row=1, column=0, sticky="w", padx=12, pady=(0, 6)
        )

        self.tables_scroll = ctk.CTkScrollableFrame(card, corner_radius=6)
        self.tables_scroll.grid(row=2, column=0, sticky="nsew", padx=12, pady=4)
        self.tables_scroll.grid_columnconfigure((0, 1), weight=1)

        foot = ctk.CTkFrame(card, fg_color="transparent")
        foot.grid(row=3, column=0, sticky="e", padx=12, pady=(6, 12))
        ctk.CTkButton(
            foot,
            text=t("export.run_excel"),
            height=38,
            width=180,
            font=("Segoe UI", 13, "bold"),
            fg_color=PRIMARY_GREEN,
            hover_color=PRIMARY_GREEN_HOVER,
            command=self.on_export_excel_click,
        ).grid(row=0, column=0)

    def build_powerbi_card(self) -> None:
        """Build M8b Power BI sales report export card. In: none. Out: None."""
        card = ctk.CTkFrame(self, corner_radius=8)
        card.grid(row=2, column=0, sticky="ew", padx=12, pady=(4, 6))
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(card, text=t("export.pbi_title"), font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, sticky="w", padx=12, pady=(10, 4)
        )
        ctk.CTkLabel(
            card,
            text=t("export.pbi_hint"),
            font=("Segoe UI", 12),
            text_color=("gray35", "gray70"),
            wraplength=820,
            justify="left",
        ).grid(row=1, column=0, sticky="w", padx=12, pady=(0, 10))
        ctk.CTkButton(
            card,
            text=t("export.run_powerbi"),
            height=38,
            width=200,
            font=("Segoe UI", 13, "bold"),
            fg_color=PRIMARY_GREEN,
            hover_color=PRIMARY_GREEN_HOVER,
            command=self.on_export_powerbi_click,
        ).grid(row=2, column=0, sticky="e", padx=12, pady=(0, 12))

    def build_status_bar(self) -> None:
        """Build bottom status bar. In: none. Out: None."""
        self.status_var = ctk.StringVar(value="")
        ctk.CTkLabel(
            self,
            textvariable=self.status_var,
            anchor="w",
            font=("Segoe UI", 11),
            text_color=("gray35", "gray70"),
        ).grid(row=3, column=0, sticky="ew", padx=12, pady=(0, 8))

    def refresh_tables(self) -> None:
        """Populate core and derived table checkboxes from Datacenter. In: none. Out: None."""
        for child in self.tables_scroll.winfo_children():
            child.destroy()
        self.table_vars = {}

        groups = list_exportable_tables(self.dc)

        core_frame = ctk.CTkFrame(self.tables_scroll, fg_color="transparent")
        core_frame.grid(row=0, column=0, sticky="nsew", padx=(4, 8), pady=4)
        ctk.CTkLabel(core_frame, text=t("export.core_group"), font=("Segoe UI", 13, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 4)
        )
        for idx, name in enumerate(groups["core"], start=1):
            var = ctk.BooleanVar(value=True)
            self.table_vars[name] = var
            ctk.CTkCheckBox(core_frame, text=name, variable=var).grid(row=idx, column=0, sticky="w", pady=2)

        der_frame = ctk.CTkFrame(self.tables_scroll, fg_color="transparent")
        der_frame.grid(row=0, column=1, sticky="nsew", padx=(8, 4), pady=4)
        ctk.CTkLabel(der_frame, text=t("export.derived_group"), font=("Segoe UI", 13, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 4)
        )
        if not groups["derived"]:
            ctk.CTkLabel(der_frame, text=t("export.no_derived"), text_color=("gray40", "gray65")).grid(
                row=1, column=0, sticky="w", pady=4
            )
        else:
            for idx, name in enumerate(groups["derived"], start=1):
                var = ctk.BooleanVar(value=True)
                self.table_vars[name] = var
                ctk.CTkCheckBox(der_frame, text=name, variable=var).grid(row=idx, column=0, sticky="w", pady=2)

    def _set_all(self, value: bool) -> None:
        """Select or deselect all exportable tables. In: value (bool). Out: None."""
        for var in self.table_vars.values():
            var.set(value)

    def on_export_excel_click(self) -> None:
        """Prompt for output .xlsx path and export selected tables via exporter.py. In: none. Out: None."""
        selected = [name for name, var in self.table_vars.items() if var.get()]
        if not selected:
            CTkMessagebox(title=t("common.warning"), message=t("export.none_selected"), icon="warning")
            return

        proj_name = self.app.active_project_dir.name if self.app.active_project_dir else "kitchen_system"
        out_path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook", "*.xlsx")],
            initialfile=f"{proj_name}_export.xlsx",
        )
        if not out_path:
            return
        try:
            res = export_tables_to_excel(self.dc, selected, out_path)
            self.status_var.set(t("export.excel_ok", count=res["tables_exported"], path=res["path"]))
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=t("export.excel_err", error=str(exc)), icon="cancel")

    def on_export_powerbi_click(self) -> None:
        """Create a Power BI sales report in the active project's PowerBI folder. In: none. Out: None."""
        project_dir = self.app.active_project_dir
        project_settings = self.app.project_settings
        if project_dir is None or project_settings is None:
            CTkMessagebox(title=t("common.error"), message=t("export.pbi_err", error="Nessun progetto attivo."), icon="cancel")
            return
        try:
            report_path = export_powerbi_sales_report(
                project_dir,
                csv_separator=project_settings.get("csv_separator", ";"),
            )
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=t("export.pbi_err", error=str(exc)), icon="cancel")
            return
        self.status_var.set(t("export.pbi_ok", path=str(report_path)))
