# FLOW: app_start -> ProjectSessionScreen -> on_open_click / on_new_click / on_demo_click / on_merge_click / on_delete_click -> project_manager

from pathlib import Path
from tkinter import filedialog
import customtkinter as ctk
from CTkMessagebox import CTkMessagebox
from ks.datacenter.project_manager import (
    create_project,
    delete_project,
    list_projects,
    merge_projects,
)
from ks.i18n.translator import get_language, t

PRIMARY_GREEN = "#2E7D32"
PRIMARY_GREEN_HOVER = "#1B5E20"
DANGER_RED = "#C62828"
DANGER_RED_HOVER = "#8E0000"

_SEP_LABELS = {";": "; (semicolon)", "\t": "TAB", "|": "| (pipe)"}
_LABEL_TO_SEP = {v: k for k, v in _SEP_LABELS.items()}


class ProjectSessionScreen(ctk.CTkFrame):
    """Startup screen for managing projects and choosing the UI language."""

    def __init__(self, master, app):
        """Initialize the project manager screen. In: master (widget), app (App). Out: None."""
        super().__init__(master)
        self.app = app
        self.selected_project: str | None = None
        self._project_buttons: dict[str, ctk.CTkButton] = {}
        self.padding_x = 12
        self.padding_y = 8

        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(2, weight=1)

        self.build_header()
        self.build_folder_bar()
        self.build_project_list()
        self.build_action_panel()
        self.build_status_bar()
        self.refresh_project_list()

    def build_header(self) -> None:
        """Build top title, subtitle and IT/EN language selector. In: none. Out: None."""
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=self.padding_x, pady=(12, 4))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(header, text=t("projects.title"), font=("Segoe UI", 18, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        ctk.CTkLabel(
            header,
            text=t("projects.subtitle"),
            font=("Segoe UI", 12),
            text_color=("gray35", "gray70"),
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        lang_frame = ctk.CTkFrame(header, fg_color="transparent")
        lang_frame.grid(row=0, column=1, rowspan=2, sticky="e")
        ctk.CTkLabel(lang_frame, text=f"{t('common.language')}:", font=("Segoe UI", 12)).grid(
            row=0, column=0, padx=(0, 6)
        )
        self.lang_selector = ctk.CTkSegmentedButton(
            lang_frame,
            values=["IT", "EN"],
            command=self.on_language_change,
            width=90,
        )
        self.lang_selector.set(get_language().upper())
        self.lang_selector.grid(row=0, column=1)

    def build_folder_bar(self) -> None:
        """Build projects folder path bar with browse button. In: none. Out: None."""
        bar = ctk.CTkFrame(self, corner_radius=8)
        bar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=self.padding_x, pady=self.padding_y)
        bar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(bar, text=t("projects.folder_label"), font=("Segoe UI", 12, "bold")).grid(
            row=0, column=0, padx=(10, 6), pady=8
        )
        self.folder_var = ctk.StringVar(value=self.app.app_config["projects_base_dir"])
        ctk.CTkLabel(bar, textvariable=self.folder_var, anchor="w", font=("Segoe UI", 12)).grid(
            row=0, column=1, sticky="ew", padx=4, pady=8
        )
        ctk.CTkButton(bar, text=t("common.browse"), width=100, command=self.on_browse_folder).grid(
            row=0, column=2, padx=(6, 10), pady=8
        )

    def build_project_list(self) -> None:
        """Build left panel with search entry and scrollable project list. In: none. Out: None."""
        left = ctk.CTkFrame(self, corner_radius=8)
        left.grid(row=2, column=0, sticky="nsew", padx=(self.padding_x, 6), pady=self.padding_y)
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(left, text=t("projects.list_title"), font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, sticky="w", padx=12, pady=(10, 4)
        )
        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh_project_list())
        ctk.CTkEntry(left, textvariable=self.search_var, placeholder_text=t("common.search")).grid(
            row=1, column=0, sticky="ew", padx=12, pady=(0, 8)
        )
        self.list_frame = ctk.CTkScrollableFrame(left, corner_radius=6)
        self.list_frame.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.list_frame.grid_columnconfigure(0, weight=1)

    def build_action_panel(self) -> None:
        """Build right panel with primary and destructive project actions. In: none. Out: None."""
        right = ctk.CTkFrame(self, corner_radius=8)
        right.grid(row=2, column=1, sticky="nsew", padx=(6, self.padding_x), pady=self.padding_y)
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(4, weight=1)

        self.open_btn = ctk.CTkButton(
            right,
            text=t("projects.open"),
            height=40,
            font=("Segoe UI", 13, "bold"),
            fg_color=PRIMARY_GREEN,
            hover_color=PRIMARY_GREEN_HOVER,
            command=self.on_open_click,
        )
        self.open_btn.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 8))

        ctk.CTkButton(
            right, text=t("projects.new"), height=36, command=self.on_new_click
        ).grid(row=1, column=0, sticky="ew", padx=16, pady=6)

        ctk.CTkButton(
            right, text=t("projects.demo"), height=36, command=self.on_demo_click
        ).grid(row=2, column=0, sticky="ew", padx=16, pady=6)

        ctk.CTkFrame(right, height=2, fg_color=("gray75", "gray30")).grid(
            row=3, column=0, sticky="ew", padx=16, pady=14
        )

        ctk.CTkButton(
            right,
            text=t("projects.merge"),
            height=36,
            fg_color=("gray70", "gray32"),
            hover_color=("gray60", "gray42"),
            text_color=("black", "white"),
            command=self.on_merge_click,
        ).grid(row=5, column=0, sticky="ew", padx=16, pady=6)

        self.delete_btn = ctk.CTkButton(
            right,
            text=t("projects.delete"),
            height=36,
            fg_color=DANGER_RED,
            hover_color=DANGER_RED_HOVER,
            command=self.on_delete_click,
        )
        self.delete_btn.grid(row=6, column=0, sticky="ew", padx=16, pady=(6, 16))

    def build_status_bar(self) -> None:
        """Build bottom non-blocking status feedback label. In: none. Out: None."""
        self.status_var = ctk.StringVar(value="")
        ctk.CTkLabel(
            self,
            textvariable=self.status_var,
            anchor="w",
            font=("Segoe UI", 11),
            text_color=("gray35", "gray70"),
        ).grid(row=3, column=0, columnspan=2, sticky="ew", padx=self.padding_x, pady=(0, 8))

    def refresh_project_list(self) -> None:
        """Reload and render the filtered list of projects. In: none. Out: None."""
        for child in self.list_frame.winfo_children():
            child.destroy()
        self._project_buttons = {}

        base_dir = Path(self.app.app_config["projects_base_dir"])
        query = self.search_var.get().strip().lower()
        projects = [p for p in list_projects(base_dir) if query in p.lower()]

        if not projects:
            ctk.CTkLabel(
                self.list_frame,
                text=t("projects.empty"),
                font=("Segoe UI", 12),
                text_color=("gray40", "gray65"),
                wraplength=360,
            ).grid(row=0, column=0, padx=12, pady=24)
            self.selected_project = None
            self._update_selection_buttons()
            return

        last_proj = self.app.app_config.get("last_opened_project")
        if self.selected_project not in projects:
            self.selected_project = last_proj if last_proj in projects else projects[0]

        for idx, name in enumerate(projects):
            btn = ctk.CTkButton(
                self.list_frame,
                text=name,
                anchor="w",
                height=34,
                command=lambda n=name: self.on_select_project(n),
            )
            btn.grid(row=idx, column=0, sticky="ew", padx=4, pady=3)
            self._project_buttons[name] = btn
        self._highlight_selection()
        self._update_selection_buttons()

    def _highlight_selection(self) -> None:
        """Highlight the currently selected project button. In: none. Out: None."""
        for name, btn in self._project_buttons.items():
            if name == self.selected_project:
                btn.configure(fg_color=PRIMARY_GREEN, hover_color=PRIMARY_GREEN_HOVER, text_color="white")
            else:
                btn.configure(fg_color=("gray82", "gray24"), hover_color=("gray72", "gray32"), text_color=("black", "white"))

    def _update_selection_buttons(self) -> None:
        """Enable or disable Open/Delete buttons based on selection. In: none. Out: None."""
        state = "normal" if self.selected_project else "disabled"
        self.open_btn.configure(state=state)
        self.delete_btn.configure(state=state)

    def on_select_project(self, name: str) -> None:
        """Select a project from the list. In: name (str). Out: None."""
        self.selected_project = name
        self._highlight_selection()
        self._update_selection_buttons()

    def on_language_change(self, value: str) -> None:
        """Switch interface language immediately. In: value (str: 'IT' or 'EN'). Out: None."""
        self.app.set_language(value.lower())

    def on_browse_folder(self) -> None:
        """Choose a new base folder for projects. In: none. Out: None."""
        chosen = filedialog.askdirectory(initialdir=self.app.app_config["projects_base_dir"])
        if chosen:
            self.app.set_projects_base_dir(chosen)
            self.folder_var.set(chosen)
            self.refresh_project_list()

    def on_open_click(self) -> None:
        """Open the selected project in the main application. In: none. Out: None."""
        if not self.selected_project:
            CTkMessagebox(title=t("common.warning"), message=t("projects.select_first"), icon="warning")
            return
        project_dir = Path(self.app.app_config["projects_base_dir"]) / self.selected_project
        self.app.open_project(project_dir)

    def on_new_click(self) -> None:
        """Open modal dialog to create a new empty project. In: none. Out: None."""
        _NewProjectDialog(self, self._create_new_project)

    def _create_new_project(self, name: str, separator: str) -> None:
        """Create a new empty project and refresh list. In: name (str), separator (str). Out: None."""
        try:
            create_project(self.app.app_config["projects_base_dir"], name, separator=separator, demo=False)
            self.selected_project = name.strip()
            self.refresh_project_list()
            self.status_var.set(t("projects.status.created", name=name.strip()))
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def on_demo_click(self) -> None:
        """Create a demo project with unique name and sample data. In: none. Out: None."""
        base_dir = Path(self.app.app_config["projects_base_dir"])
        existing = set(list_projects(base_dir))
        candidate = "Demo_Kitchen"
        idx = 2
        while candidate in existing:
            candidate = f"Demo_Kitchen_{idx}"
            idx += 1
        try:
            create_project(base_dir, candidate, separator=";", demo=True)
            self.selected_project = candidate
            self.refresh_project_list()
            self.status_var.set(t("projects.status.demo_created", name=candidate))
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def on_merge_click(self) -> None:
        """Open modal dialog to merge 2+ existing projects. In: none. Out: None."""
        projects = list_projects(self.app.app_config["projects_base_dir"])
        if len(projects) < 2:
            CTkMessagebox(title=t("common.warning"), message=t("projects.merge_dialog.need_two"), icon="warning")
            return
        _MergeProjectsDialog(self, projects, self._run_merge_projects)

    def _run_merge_projects(self, sources: list[str], target_name: str, separator: str) -> None:
        """Execute project merge and refresh list. In: sources (list[str]), target_name (str), separator (str). Out: None."""
        try:
            merge_projects(self.app.app_config["projects_base_dir"], sources, target_name, separator=separator)
            self.selected_project = target_name.strip()
            self.refresh_project_list()
            self.status_var.set(t("projects.status.merged", name=target_name.strip()))
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def on_delete_click(self) -> None:
        """Delete the selected project after double confirmation. In: none. Out: None."""
        if not self.selected_project:
            return
        name = self.selected_project
        msg1 = CTkMessagebox(
            title=t("common.warning"),
            message=t("projects.delete_confirm_1", name=name),
            icon="warning",
            option_1=t("common.cancel"),
            option_2=t("common.delete"),
        )
        if msg1.get() != t("common.delete"):
            return
        msg2 = CTkMessagebox(
            title=t("common.warning"),
            message=t("projects.delete_confirm_2", name=name),
            icon="cancel",
            option_1=t("common.cancel"),
            option_2=t("common.delete"),
        )
        if msg2.get() != t("common.delete"):
            return
        try:
            delete_project(self.app.app_config["projects_base_dir"], name)
            self.selected_project = None
            self.refresh_project_list()
            self.status_var.set(t("projects.status.deleted", name=name))
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")


class _NewProjectDialog(ctk.CTkToplevel):
    """Modal dialog for creating a new empty project."""

    def __init__(self, parent, on_confirm):
        """Build new project dialog. In: parent (widget), on_confirm (callable). Out: None."""
        super().__init__(parent)
        self.on_confirm = on_confirm
        self.title(t("projects.new_dialog.title"))
        self.geometry("400x210")
        self.resizable(False, False)
        self.grab_set()
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text=t("projects.new_dialog.name"), anchor="w").grid(
            row=0, column=0, sticky="ew", padx=16, pady=(14, 4)
        )
        self.name_entry = ctk.CTkEntry(self)
        self.name_entry.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))

        ctk.CTkLabel(self, text=t("projects.new_dialog.separator"), anchor="w").grid(
            row=2, column=0, sticky="ew", padx=16, pady=(4, 4)
        )
        self.sep_combo = ctk.CTkComboBox(self, values=list(_SEP_LABELS.values()), state="readonly")
        self.sep_combo.set(_SEP_LABELS[";"])
        self.sep_combo.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 14))

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.grid(row=4, column=0, sticky="e", padx=16, pady=(0, 14))
        ctk.CTkButton(btn_row, text=t("common.cancel"), width=90, command=self.destroy).grid(row=0, column=0, padx=(0, 8))
        ctk.CTkButton(
            btn_row,
            text=t("projects.new_dialog.create"),
            width=120,
            fg_color=PRIMARY_GREEN,
            hover_color=PRIMARY_GREEN_HOVER,
            command=self._submit,
        ).grid(row=0, column=1)
        self.name_entry.focus_set()

    def _submit(self) -> None:
        """Validate name and invoke callback. In: none. Out: None."""
        name = self.name_entry.get().strip()
        if not name:
            CTkMessagebox(title=t("common.warning"), message=t("projects.new_dialog.invalid_name"), icon="warning")
            return
        sep = _LABEL_TO_SEP.get(self.sep_combo.get(), ";")
        self.destroy()
        self.on_confirm(name, sep)


class _MergeProjectsDialog(ctk.CTkToplevel):
    """Modal dialog for selecting 2+ projects to merge into a new project."""

    def __init__(self, parent, project_names: list[str], on_confirm):
        """Build merge projects dialog. In: parent (widget), project_names (list[str]), on_confirm (callable). Out: None."""
        super().__init__(parent)
        self.on_confirm = on_confirm
        self.title(t("projects.merge_dialog.title"))
        self.geometry("440x380")
        self.resizable(False, False)
        self.grab_set()
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(self, text=t("projects.merge_dialog.select_label"), anchor="w").grid(
            row=0, column=0, sticky="ew", padx=16, pady=(14, 4)
        )
        scroll = ctk.CTkScrollableFrame(self, height=140)
        scroll.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 8))
        self.vars: dict[str, ctk.BooleanVar] = {}
        for idx, name in enumerate(project_names):
            var = ctk.BooleanVar(value=False)
            self.vars[name] = var
            ctk.CTkCheckBox(scroll, text=name, variable=var).grid(row=idx, column=0, sticky="w", padx=6, pady=3)

        ctk.CTkLabel(self, text=t("projects.merge_dialog.target_name"), anchor="w").grid(
            row=2, column=0, sticky="ew", padx=16, pady=(4, 4)
        )
        self.target_entry = ctk.CTkEntry(self)
        self.target_entry.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 8))

        self.sep_combo = ctk.CTkComboBox(self, values=list(_SEP_LABELS.values()), state="readonly")
        self.sep_combo.set(_SEP_LABELS[";"])
        self.sep_combo.grid(row=4, column=0, sticky="ew", padx=16, pady=(0, 12))

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.grid(row=5, column=0, sticky="e", padx=16, pady=(0, 14))
        ctk.CTkButton(btn_row, text=t("common.cancel"), width=90, command=self.destroy).grid(row=0, column=0, padx=(0, 8))
        ctk.CTkButton(
            btn_row,
            text=t("projects.merge_dialog.run"),
            width=110,
            fg_color=PRIMARY_GREEN,
            hover_color=PRIMARY_GREEN_HOVER,
            command=self._submit,
        ).grid(row=0, column=1)

    def _submit(self) -> None:
        """Validate selection and invoke merge callback. In: none. Out: None."""
        selected = [name for name, var in self.vars.items() if var.get()]
        if len(selected) < 2:
            CTkMessagebox(title=t("common.warning"), message=t("projects.merge_dialog.need_two"), icon="warning")
            return
        target = self.target_entry.get().strip()
        if not target:
            CTkMessagebox(title=t("common.warning"), message=t("projects.new_dialog.invalid_name"), icon="warning")
            return
        sep = _LABEL_TO_SEP.get(self.sep_combo.get(), ";")
        self.destroy()
        self.on_confirm(selected, target, sep)
