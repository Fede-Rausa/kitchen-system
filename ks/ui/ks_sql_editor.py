# FLOW: table_select -> load_table_query -> execute_query -> refresh_viewer
# FLOW: save_query -> save_query_to_json -> update_table_list
# FLOW: execute_button -> execute_query -> refresh_viewer
# FLOW: export_csv -> execute_query -> save_csv

from datetime import date, time
from pathlib import Path
import customtkinter as ctk
import polars as pl
from CTkMessagebox import CTkMessagebox

from ks.datacenter.sql_editor_logic import (
    load_queries,
    save_queries,
    get_default_views,
    ensure_default_queries,
    get_table_type,
    get_table_query,
    get_table_row_count,
    get_table_columns,
    apply_row_limit,
    execute_sql_query,
    create_calculated_table,
    delete_calculated_table,
    save_calculated_table_csv,
    get_calculated_dir,
)
from ks.i18n.translator import t


class SQLEditorScreen(ctk.CTkFrame):
    """SQL Editor screen with sidebar for tables, SQL editor, and table viewer."""

    def __init__(self, master, app):
        """Initialize the SQL Editor screen. In: master, app (App). Out: None."""
        super().__init__(master)
        self.app = app
        self.dc = app.dc
        self.project_dir = app.active_project_dir
        self.queries: list[dict] = []
        self.selected_table: str | None = None
        self.selected_table_type: str | None = None

        # Ensure default queries exist
        ensure_default_queries(self.project_dir)
        self.queries = load_queries(self.project_dir)

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.build_header()
        self.build_sidebar()
        self.build_right_panel_frame()
        self.build_editor_panel()
        self.build_viewer_panel()
        self.refresh_table_list()

    def build_header(self) -> None:
        """Build screen title and subtitle. In: none. Out: None."""
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=3, sticky="ew", padx=12, pady=(10, 4))
        ctk.CTkLabel(hdr, text=t("SQL editor"), font=("Segoe UI", 18, "bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(hdr, text=t("write sql queries to explore your data. Select a table from the list to get started."), font=("Segoe UI", 12), text_color=("gray35", "gray70")).grid(
            row=1, column=0, sticky="w"
        )

    def build_sidebar(self) -> None:
        """Build left sidebar with table list divided by category. In: none. Out: None."""
        sidebar = ctk.CTkFrame(self, corner_radius=8, width=220)
        sidebar.grid(row=1, column=0, rowspan=2, sticky="nsew", padx=(12, 6), pady=6)
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(1, weight=1)

        # Scrollable frame for table list
        self.table_list_scroll = ctk.CTkScrollableFrame(sidebar, corner_radius=6)
        self.table_list_scroll.grid(row=1, column=0, sticky="nsew", padx=10, pady=4)
        self.table_list_scroll.grid_columnconfigure(0, weight=1)

        # Refresh button
        ctk.CTkButton(
            sidebar,
            text=t("refresh"),
            height=30,
            command=self.refresh_table_list,
        ).grid(row=2, column=0, sticky="ew", padx=10, pady=(4, 10))

    def build_right_panel_frame(self) -> None:
        """Build nested frame to contain editor and viewer panels. In: none. Out: None."""
        self.right_panel_frame = ctk.CTkFrame(self, corner_radius=0)
        self.right_panel_frame.grid(row=1, column=1, sticky="nsew", padx=(6, 6), pady=6)
        self.right_panel_frame.grid_columnconfigure(0, weight=1)
        self.right_panel_frame.grid_rowconfigure(0, weight=1)
        self.right_panel_frame.grid_rowconfigure(1, weight=1)

    def build_editor_panel(self) -> None:
        """Build top-right panel with SQL editor and execute buttons. In: none. Out: None."""
        editor = ctk.CTkFrame(self.right_panel_frame)#, corner_radius=8)
        editor.grid(row=0, column=0, sticky="news", padx=0, pady=0)
        editor.grid_columnconfigure(0, weight=1)
        editor.grid_rowconfigure(1, weight=1)

        # Table info bar
        info_bar = ctk.CTkFrame(editor, fg_color="transparent")
        info_bar.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 4))
        info_bar.grid_columnconfigure(0, weight=1)

        self.selected_table_var = ctk.StringVar(value=t("no_selection"))
        ctk.CTkLabel(info_bar, textvariable=self.selected_table_var, font=("Segoe UI", 12, "bold")).grid(
            row=0, column=0, sticky="w"
        )

        self.table_type_var = ctk.StringVar(value="")
        ctk.CTkLabel(info_bar, textvariable=self.table_type_var, font=("Segoe UI", 11), text_color=("gray40", "gray60")).grid(
            row=0, column=1, sticky="e", padx=(10, 0)
        )

        # SQL text editor
        self.sql_text_area = ctk.CTkTextbox(editor, wrap="word", font=("Consolas", 11), height=120)
        self.sql_text_area.grid(row=1, column=0, sticky="ew", padx=10, pady=4)

        # Execute buttons
        btn_frame = ctk.CTkFrame(editor, fg_color="transparent")
        btn_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=(4, 10))
        btn_frame.grid_columnconfigure((0, 1, 2), weight=1)

        ctk.CTkButton(
            btn_frame,
            text=t("execute"),
            height=36,
            font=("Segoe UI", 12, "bold"),
            command=self.on_execute_query,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 4))

        ctk.CTkButton(
            btn_frame,
            text=t("save_query"),
            height=36,
            fg_color="#1976D2",
            hover_color="#1565C0",
            command=self.on_save_query,
        ).grid(row=0, column=1, sticky="ew", padx=2)

        ctk.CTkButton(
            btn_frame,
            text=t("delete"),
            height=36,
            fg_color="#C62828",
            hover_color="#B71C1C",
            command=self.on_delete_query,
        ).grid(row=0, column=2, sticky="ew", padx=(4, 0))

    def build_viewer_panel(self) -> None:
        """Build bottom-right panel with table viewer. In: none. Out: None."""
        viewer = ctk.CTkFrame(self.right_panel_frame)#, corner_radius=8)
        viewer.grid(row=1, column=0, sticky="nsew", padx=0, pady=(0, 0))
        viewer.grid_columnconfigure(0, weight=1)
        viewer.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(viewer, text=t("viewer"), font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, sticky="w", padx=10, pady=(10, 4)
        )

        # Table viewer container
        self.viewer_container = ctk.CTkScrollableFrame(viewer, corner_radius=6)
        self.viewer_container.grid(row=1, column=0, sticky="nsew", padx=10, pady=4)
        self.viewer_container.grid_columnconfigure(0, weight=1)

        # Export button
        ctk.CTkButton(
            viewer,
            text=t("export_csv"),
            height=30,
            command=self.on_export_csv,
        ).grid(row=2, column=0, sticky="e", padx=10, pady=(4, 10))

    def refresh_table_list(self) -> None:
        """Populate sidebar with tables divided by category. In: none. Out: None."""
        for child in self.table_list_scroll.winfo_children():
            child.destroy()

        self.queries = load_queries(self.project_dir)

        # Default tables (core tables from datacenter)
        core_tables = [name for name in self.dc.get_all_table_names() if name not in [q["name"] for q in self.queries]]
        if core_tables:
            self._add_table_category(t("default_tables"), core_tables, "default")

        # Saved tables
        saved_tables = [q["name"] for q in self.queries if q["type"] == "saved"]
        if saved_tables:
            self._add_table_category(t("saved_tables"), saved_tables, "saved")

        # Views
        view_tables = [q["name"] for q in self.queries if q["type"] == "view"]
        if view_tables:
            self._add_table_category(t("views"), view_tables, "view")

    def _add_table_category(self, title: str, tables: list[str], category_type: str) -> None:
        """Add a category section to the table list. In: title (str), tables (list[str]), category_type (str). Out: None."""
        if not tables:
            return

        # Category header
        ctk.CTkLabel(
            self.table_list_scroll,
            text=title,
            font=("Segoe UI", 12, "bold"),
            text_color=("gray35", "gray70"),
        ).grid(sticky="w", padx=8, pady=(8, 4))

        # Table buttons with expandable column list
        for table_name in tables:
            table_type = get_table_type(table_name, self.queries) or "default"
            is_selected = table_name == self.selected_table

            row_frame = ctk.CTkFrame(self.table_list_scroll, fg_color="transparent")
            row_frame.grid(sticky="ew", padx=4, pady=2)
            row_frame.grid_columnconfigure(0, weight=1)

            btn = ctk.CTkButton(
                row_frame,
                text=table_name,
                anchor="w",
                height=32,
                fg_color="#2E7D32" if is_selected else ("gray82", "gray24"),
                hover_color="#1B5E20" if is_selected else ("gray72", "gray32"),
                text_color="white" if is_selected else ("black", "white"),
                command=lambda name=table_name, typ=table_type: self.on_table_select(name, typ),
            )
            btn.grid(row=0, column=0, sticky="ew")

            toggle = ctk.CTkButton(
                row_frame,
                text="▸",
                width=28,
                height=32,
                fg_color="transparent",
                text_color=("gray30", "gray75"),
                hover_color=("gray72", "gray32"),
                command=lambda name=table_name, f=row_frame: self.on_toggle_columns(name, f),
            )
            toggle.grid(row=0, column=1, padx=(2, 0))

    def on_toggle_columns(self, table_name: str, row_frame) -> None:
        """Expand or collapse the column list under a table. In: table_name (str), row_frame (CTkFrame). Out: None."""
        existing = getattr(row_frame, "_columns_frame", None)
        if existing is not None:
            existing.destroy()
            row_frame._columns_frame = None
            return

        columns = get_table_columns(self.dc, table_name)
        if not columns:
            return

        columns_frame = ctk.CTkFrame(row_frame, fg_color="transparent")
        columns_frame.grid(row=1, column=0, columnspan=2, sticky="ew", padx=(12, 0), pady=(2, 4))
        row_frame._columns_frame = columns_frame

        for col_name, col_type in columns:
            ctk.CTkLabel(
                columns_frame,
                text=f"{col_name}  ({col_type})",
                font=("Consolas", 10),
                anchor="w",
                text_color=("gray35", "gray70"),
            ).grid(sticky="ew", padx=4, pady=1)

    def on_table_select(self, table_name: str, table_type: str) -> None:
        """Select a table and load its query (if calculated) or generate SELECT query (if default). In: table_name (str), table_type (str). Out: None."""
        self.selected_table = table_name
        self.selected_table_type = table_type

        self.selected_table_var.set(table_name)
        self.table_type_var.set(f"({table_type})")

        # Load or generate query
        if table_type in ("saved", "view"):
            query = get_table_query(table_name, self.queries)
            if query:
                query = self._limit_query_if_needed(table_name, query)
                self.sql_text_area.delete("1.0", "end")
                self.sql_text_area.insert("1.0", query)
        else:
            # Default table - generate SELECT * query
            query = self._limit_query_if_needed(table_name, f"SELECT * FROM {table_name};")
            self.sql_text_area.delete("1.0", "end")
            self.sql_text_area.insert("1.0", query)

        # Execute the query to show data
        self.on_execute_query()

    def _limit_query_if_needed(self, table_name: str, query: str) -> str:
        """Append LIMIT to a query when the table exceeds the configured max rows. In: table_name (str), query (str). Out: query (str)."""
        max_rows = int(self.app.project_settings.get("sql_max_rows", 100))
        try:
            if get_table_row_count(self.dc, table_name) > max_rows:
                return apply_row_limit(query, max_rows)
        except Exception:
            pass
        return query

    def on_execute_query(self) -> None:
        """Execute the current SQL query and display results. In: none. Out: None."""
        query = self.sql_text_area.get("1.0", "end-1c").strip()
        if not query:
            return

        try:
            result_df = execute_sql_query(self.dc, query)

            # Clear previous viewer content
            for child in self.viewer_container.winfo_children():
                child.destroy()

            # Display results as a table
            self._display_dataframe(result_df)

        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def _display_dataframe(self, df: pl.DataFrame) -> None:
        """Display a Polars DataFrame in the viewer with bordered, alternating-row cells. In: df (pl.DataFrame). Out: None."""
        if df.is_empty():
            ctk.CTkLabel(
                self.viewer_container,
                text=t("no_data"),
                text_color=("gray40", "gray65"),
            ).grid(padx=10, pady=20)
            return

        header_bg = ("gray75", "gray30")
        row_bg = ("gray88", "gray22")

        # Header row
        for col_idx, col_name in enumerate(df.columns):
            header = ctk.CTkLabel(
                self.viewer_container,
                text=col_name,
                font=("Segoe UI", 10, "bold"),
                anchor="w",
                padx=8,
                pady=4,
                text_color=("gray10", "gray90"),
                fg_color=header_bg,
                corner_radius=0,
            )
            header.grid(row=0, column=col_idx, sticky="ew")

        # Data rows: one grey background every other row
        records = df.to_dicts()
        for row_idx, row in enumerate(records, start=1):
            bg = row_bg if row_idx % 2 == 0 else "transparent"
            for col_idx, col_name in enumerate(df.columns):
                value = row.get(col_name)
                if value is None:
                    display_value = "NULL"
                elif isinstance(value, (date, time)):
                    display_value = str(value)
                elif isinstance(value, float):
                    display_value = f"{value:.2f}"
                else:
                    display_value = str(value)

                cell = ctk.CTkLabel(
                    self.viewer_container,
                    text=display_value,
                    anchor="w",
                    padx=8,
                    pady=4,
                    text_color=("gray10", "gray90"),
                    fg_color=bg,
                    corner_radius=0,
                )
                cell.grid(row=row_idx, column=col_idx, sticky="ew")

        # Configure column weights
        for col_idx in range(len(df.columns)):
            self.viewer_container.grid_columnconfigure(col_idx, weight=1)

    def on_save_query(self) -> None:
        """Save the current query as a new calculated table. In: none. Out: None."""
        query = self.sql_text_area.get("1.0", "end-1c").strip()
        if not query:
            CTkMessagebox(title=t("common.warning"), message=t("no_query"), icon="warning")
            return

        # Get table name from user
        dialog = ctk.CTkInputDialog(text=t("prompt_name"), title=t("save_query"))
        table_name = dialog.get_input()
        if not table_name:
            return

        # Validate table name
        if table_name in self.dc.get_all_table_names():
            CTkMessagebox(
                title=t("common.error"),
                message=t("name_exists", name=table_name),
                icon="cancel",
            )
            return

        # Ask for table type
        type_dialog = ctk.CTkInputDialog(text=t("prompt_type"), title=t("save_query"))
        table_type = type_dialog.get_input()
        if table_type not in ("saved", "view"):
            CTkMessagebox(
                title=t("common.error"),
                message=t("invalid_type"),
                icon="cancel",
            )
            return

        # Ask if user wants to execute immediately
        msg = CTkMessagebox(
            title=t("common.question"),
            message=t("execute_now"),
            icon="question",
            option_1=t("common.no"),
            option_2=t("common.yes"),
        )
        execute_now = msg.get() == t("common.yes")

        # Save query
        self.queries.append({"name": table_name, "type": table_type, "query": query})
        save_queries(self.project_dir, self.queries)

        if execute_now:
            try:
                create_calculated_table(self.dc, table_name, table_type, query, export_to_csv=(table_type == "saved"))
                CTkMessagebox(title=t("common.success"), message=t("saved_success"), icon="check")
            except Exception as exc:
                CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")
        else:
            CTkMessagebox(title=t("common.success"), message=t("saved_success"), icon="check")

        self.refresh_table_list()

    def on_delete_query(self) -> None:
        """Delete the selected query. In: none. Out: None."""
        if not self.selected_table:
            CTkMessagebox(title=t("common.warning"), message=t("no_selection"), icon="warning")
            return

        if self.selected_table_type == "default":
            CTkMessagebox(title=t("common.error"), message=t("cannot_delete_default"), icon="cancel")
            return

        # Confirm deletion
        msg = CTkMessagebox(
            title=t("common.warning"),
            message=t("delete_confirm", name=self.selected_table),
            icon="warning",
            option_1=t("common.cancel"),
            option_2=t("common.delete"),
        )
        if msg.get() != t("common.delete"):
            return

        # Remove from queries
        self.queries = [q for q in self.queries if q["name"] != self.selected_table]
        save_queries(self.project_dir, self.queries)

        # Remove from derived tables if exists
        delete_calculated_table(self.dc, self.selected_table)

        # Clear selection
        self.selected_table = None
        self.selected_table_type = None
        self.selected_table_var.set(t("no_selection"))
        self.table_type_var.set("")
        self.sql_text_area.delete("1.0", "end")

        CTkMessagebox(title=t("common.success"), message=t("deleted_success"), icon="check")
        self.refresh_table_list()

    def on_export_csv(self) -> None:
        """Export the currently displayed table to CSV. In: none. Out: None."""
        if not self.selected_table:
            CTkMessagebox(title=t("common.warning"), message=t("no_selection"), icon="warning")
            return

        query = self.sql_text_area.get("1.0", "end-1c").strip()
        if not query:
            CTkMessagebox(title=t("common.warning"), message=t("no_query"), icon="warning")
            return

        try:
            result_df = execute_sql_query(self.dc, query)
            calc_dir = get_calculated_dir(self.project_dir)
            calc_dir.mkdir(parents=True, exist_ok=True)
            csv_path = calc_dir / f"{self.selected_table}.csv"
            result_df.write_csv(csv_path, separator=self.dc.separator)
            CTkMessagebox(
                title=t("common.success"),
                message=t("exported_success", path=str(csv_path)),
                icon="check",
            )
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")
