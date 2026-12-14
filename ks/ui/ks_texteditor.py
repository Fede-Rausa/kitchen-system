# FLOW: note_select -> confirm_unsaved -> load_note -> edit -> on_save_click -> write_text
# FLOW: calc_run -> safe_evaluate_arithmetic -> on_insert_calc_click -> insert into text_area

from pathlib import Path
import customtkinter as ctk
from CTkMessagebox import CTkMessagebox
from ks.datacenter.notebook_logic import safe_evaluate_arithmetic, safe_resolve_note_path
from ks.i18n.translator import t

PRIMARY_GREEN = "#2E7D32"
PRIMARY_GREEN_HOVER = "#1B5E20"
DANGER_RED = "#C62828"
DANGER_RED_HOVER = "#8E0000"


class NotebookScreen(ctk.CTkFrame):
    """Module 7 Notebook (.txt/.md plain text) and collapsible AST calculator screen."""

    def __init__(self, master, app):
        """Initialize the Notebook screen scoped to the active project's notes/ folder. In: master, app (App). Out: None."""
        super().__init__(master)
        self.app = app
        self.notes_dir = self.app.active_project_dir / "notes"
        self.notes_dir.mkdir(parents=True, exist_ok=True)
        self.current_file: str | None = None
        self.dirty = False

        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=7)
        self.grid_rowconfigure(1, weight=1)

        self.build_header()
        self.build_sidebar()
        self.build_editor_panel()
        self.build_status_bar()
        self.refresh_file_list()

    def build_header(self) -> None:
        """Build screen title and subtitle. In: none. Out: None."""
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=(10, 4))
        ctk.CTkLabel(hdr, text=t("notes.title"), font=("Segoe UI", 18, "bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(hdr, text=t("notes.subtitle"), font=("Segoe UI", 12), text_color=("gray35", "gray70")).grid(
            row=1, column=0, sticky="w"
        )

    def build_sidebar(self) -> None:
        """Build left sidebar with file list and New/Rename/Delete actions. In: none. Out: None."""
        left = ctk.CTkFrame(self, corner_radius=8)
        left.grid(row=1, column=0, sticky="nsew", padx=(12, 6), pady=6)
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(left, text=t("notes.files"), font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, sticky="w", padx=12, pady=(10, 4)
        )
        self.file_list_scroll = ctk.CTkScrollableFrame(left, corner_radius=6)
        self.file_list_scroll.grid(row=1, column=0, sticky="nsew", padx=10, pady=4)
        self.file_list_scroll.grid_columnconfigure(0, weight=1)

        btns = ctk.CTkFrame(left, fg_color="transparent")
        btns.grid(row=2, column=0, sticky="ew", padx=10, pady=(6, 10))
        btns.grid_columnconfigure((0, 1, 2), weight=1)
        ctk.CTkButton(btns, text=t("notes.new"), command=self.on_new_file).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ctk.CTkButton(btns, text=t("notes.rename"), command=self.on_rename_file).grid(row=0, column=1, sticky="ew", padx=2)
        ctk.CTkButton(
            btns,
            text=t("notes.delete"),
            fg_color=DANGER_RED,
            hover_color=DANGER_RED_HOVER,
            command=self.on_delete_file,
        ).grid(row=0, column=2, sticky="ew", padx=(4, 0))

    def build_editor_panel(self) -> None:
        """Build right area with collapsible calculator, plain text area and Save/Clear bar. In: none. Out: None."""
        right = ctk.CTkFrame(self, corner_radius=8)
        right.grid(row=1, column=1, sticky="nsew", padx=(6, 12), pady=6)
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(2, weight=1)

        top = ctk.CTkFrame(right, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 4))
        top.grid_columnconfigure(1, weight=1)

        self.active_file_var = ctk.StringVar(value="—")
        ctk.CTkLabel(top, textvariable=self.active_file_var, font=("Segoe UI", 14, "bold")).grid(row=0, column=0, sticky="w")
        self.unsaved_label = ctk.CTkLabel(top, text="", font=("Segoe UI", 11, "bold"), text_color="#E67E22")
        self.unsaved_label.grid(row=0, column=1, sticky="w", padx=10)

        self.calc_toggle = ctk.CTkSwitch(top, text=t("notes.calc_toggle"), command=self.on_toggle_calc)
        self.calc_toggle.select()
        self.calc_toggle.grid(row=0, column=2, sticky="e")

        # Collapsible calculator
        self.calc_panel = ctk.CTkFrame(right, corner_radius=6)
        self.calc_panel.grid(row=1, column=0, sticky="ew", padx=10, pady=4)
        self.calc_panel.grid_columnconfigure(0, weight=1)

        self.expr_entry = ctk.CTkEntry(self.calc_panel, placeholder_text=t("notes.calc_placeholder"))
        self.expr_entry.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
        self.expr_entry.bind("<Return>", lambda _e: self.on_compute_calc())

        calc_btns = ctk.CTkFrame(self.calc_panel, fg_color="transparent")
        calc_btns.grid(row=0, column=1, padx=(0, 8), pady=(8, 4))
        ctk.CTkButton(calc_btns, text=t("notes.calc_run"), width=85, command=self.on_compute_calc).grid(row=0, column=0, padx=(0, 6))
        ctk.CTkButton(calc_btns, text=t("notes.calc_insert"), width=115, command=self.on_insert_calc).grid(row=0, column=1)

        self.calc_result_var = ctk.StringVar(value=t("notes.calc_result", val="—"))
        ctk.CTkLabel(self.calc_panel, textvariable=self.calc_result_var, font=("Segoe UI", 12, "bold")).grid(
            row=1, column=0, columnspan=2, sticky="w", padx=8, pady=(0, 8)
        )

        # Plain text editor
        self.text_area = ctk.CTkTextbox(right, wrap="word")
        self.text_area.grid(row=2, column=0, sticky="nsew", padx=10, pady=4)
        self.text_area.bind("<KeyRelease>", lambda _e: self._mark_dirty())

        foot = ctk.CTkFrame(right, fg_color="transparent")
        foot.grid(row=3, column=0, sticky="ew", padx=10, pady=(4, 10))
        foot.grid_columnconfigure(0, weight=1)
        ctk.CTkButton(foot, text=t("notes.clear"), width=110, command=self.on_clear_text).grid(row=0, column=1, padx=(0, 8))
        ctk.CTkButton(
            foot,
            text=t("notes.save"),
            width=140,
            font=("Segoe UI", 13, "bold"),
            fg_color=PRIMARY_GREEN,
            hover_color=PRIMARY_GREEN_HOVER,
            command=self.on_save_click,
        ).grid(row=0, column=2)

    def build_status_bar(self) -> None:
        """Build bottom status feedback bar. In: none. Out: None."""
        self.status_var = ctk.StringVar(value="")
        ctk.CTkLabel(
            self,
            textvariable=self.status_var,
            anchor="w",
            font=("Segoe UI", 11),
            text_color=("gray35", "gray70"),
        ).grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=(0, 8))

    def _mark_dirty(self) -> None:
        """Mark the open note as modified. In: none. Out: None."""
        if self.current_file is not None:
            self.dirty = True
            self.unsaved_label.configure(text=t("notes.unsaved"))

    def _clear_dirty(self) -> None:
        """Reset unsaved state indicator. In: none. Out: None."""
        self.dirty = False
        self.unsaved_label.configure(text="")

    def _confirm_discard_if_dirty(self) -> bool:
        """Warn user before discarding unsaved edits. In: none. Out: True if safe to proceed."""
        if not self.dirty or not self.current_file:
            return True
        dlg = CTkMessagebox(
            title=t("common.warning"),
            message=t("notes.unsaved_confirm", name=self.current_file),
            icon="warning",
            option_1=t("common.cancel"),
            option_2=t("common.ok"),
        )
        return dlg.get() == t("common.ok")

    def list_note_files(self) -> list[str]:
        """List .txt and .md files in notes/. In: none. Out: sorted list[str]."""
        files = [p.name for p in self.notes_dir.iterdir() if p.is_file() and p.suffix.lower() in {".txt", ".md"}]
        return sorted(files)

    def refresh_file_list(self) -> None:
        """Render the note file list in the sidebar. In: none. Out: None."""
        for child in self.file_list_scroll.winfo_children():
            child.destroy()

        files = self.list_note_files()
        if not files:
            ctk.CTkLabel(self.file_list_scroll, text=t("notes.empty"), text_color=("gray40", "gray65"), wraplength=200).grid(
                row=0, column=0, padx=8, pady=24
            )
            self.current_file = None
            self.active_file_var.set("—")
            self.text_area.delete("1.0", "end")
            self._clear_dirty()
            return

        if self.current_file not in files:
            self.current_file = files[0]

        for idx, fname in enumerate(files):
            is_sel = fname == self.current_file
            ctk.CTkButton(
                self.file_list_scroll,
                text=fname,
                anchor="w",
                height=32,
                fg_color=PRIMARY_GREEN if is_sel else ("gray82", "gray24"),
                hover_color=PRIMARY_GREEN_HOVER if is_sel else ("gray72", "gray32"),
                text_color="white" if is_sel else ("black", "white"),
                command=lambda n=fname: self.on_select_file(n),
            ).grid(row=idx, column=0, sticky="ew", padx=4, pady=2)

        self._load_file_into_editor(self.current_file)

    def _load_file_into_editor(self, filename: str) -> None:
        """Read note text into the editor and clear dirty flag. In: filename (str). Out: None."""
        path = safe_resolve_note_path(self.notes_dir, filename)
        self.text_area.delete("1.0", "end")
        if path.exists():
            self.text_area.insert("1.0", path.read_text(encoding="utf-8"))
        self.active_file_var.set(filename)
        self._clear_dirty()

    def on_select_file(self, filename: str) -> None:
        """Switch to another note after checking unsaved edits. In: filename (str). Out: None."""
        if filename == self.current_file or not self._confirm_discard_if_dirty():
            return
        self.current_file = filename
        self.refresh_file_list()

    def on_new_file(self) -> None:
        """Create a new .txt or .md note without overwriting existing files. In: none. Out: None."""
        if not self._confirm_discard_if_dirty():
            return
        dialog = ctk.CTkInputDialog(text=t("notes.prompt_new"), title=t("notes.new"))
        raw = dialog.get_input()
        if not raw:
            return
        try:
            path = safe_resolve_note_path(self.notes_dir, raw)
            if path.exists():
                CTkMessagebox(title=t("common.warning"), message=t("notes.exists", name=path.name), icon="warning")
                return
            path.write_text("", encoding="utf-8")
            self.current_file = path.name
            self.refresh_file_list()
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def on_rename_file(self) -> None:
        """Rename the current note without overwriting an existing file. In: none. Out: None."""
        if not self.current_file or not self._confirm_discard_if_dirty():
            return
        dialog = ctk.CTkInputDialog(text=t("notes.prompt_rename"), title=t("notes.rename"))
        raw = dialog.get_input()
        if not raw:
            return
        try:
            old_path = safe_resolve_note_path(self.notes_dir, self.current_file)
            new_path = safe_resolve_note_path(self.notes_dir, raw)
            if new_path.exists():
                CTkMessagebox(title=t("common.warning"), message=t("notes.exists", name=new_path.name), icon="warning")
                return
            old_path.rename(new_path)
            self.current_file = new_path.name
            self.refresh_file_list()
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def on_delete_file(self) -> None:
        """Delete the current note after user confirmation. In: none. Out: None."""
        if not self.current_file:
            return
        dlg = CTkMessagebox(
            title=t("common.warning"),
            message=t("notes.delete_confirm", name=self.current_file),
            icon="warning",
            option_1=t("common.cancel"),
            option_2=t("common.delete"),
        )
        if dlg.get() != t("common.delete"):
            return
        try:
            path = safe_resolve_note_path(self.notes_dir, self.current_file)
            if path.exists():
                path.unlink()
            self.current_file = None
            self._clear_dirty()
            self.refresh_file_list()
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def on_save_click(self) -> None:
        """Save editor content to the current note file (or prompt for a name if none open). In: none. Out: None."""
        if not self.current_file:
            self.on_new_file()
            if not self.current_file:
                return
        try:
            path = safe_resolve_note_path(self.notes_dir, self.current_file)
            path.write_text(self.text_area.get("1.0", "end-1c"), encoding="utf-8")
            self._clear_dirty()
            self.status_var.set(t("notes.saved", name=path.name))
        except Exception as exc:
            CTkMessagebox(title=t("common.error"), message=str(exc), icon="cancel")

    def on_clear_text(self) -> None:
        """Clear editor text area and mark dirty. In: none. Out: None."""
        self.text_area.delete("1.0", "end")
        self._mark_dirty()

    def on_toggle_calc(self) -> None:
        """Show or hide the arithmetic calculator panel. In: none. Out: None."""
        if self.calc_toggle.get():
            self.calc_panel.grid()
        else:
            self.calc_panel.grid_remove()

    def on_compute_calc(self) -> None:
        """Evaluate the calculator expression using safe AST evaluation. In: none. Out: None."""
        expr = self.expr_entry.get().strip()
        try:
            value = safe_evaluate_arithmetic(expr)
            self.calc_result_var.set(t("notes.calc_result", val=value))
        except Exception as exc:
            self.calc_result_var.set(t("notes.calc_result", val=str(exc)))

    def on_insert_calc(self) -> None:
        """Compute and append 'expression = result' to the open note. In: none. Out: None."""
        expr = self.expr_entry.get().strip()
        if not expr:
            return
        try:
            value = safe_evaluate_arithmetic(expr)
            self.calc_result_var.set(t("notes.calc_result", val=value))
            current = self.text_area.get("1.0", "end-1c")
            line = f"\n{expr} = {value}" if current else f"{expr} = {value}"
            self.text_area.insert("end", line)
            self.text_area.see("end")
            self._mark_dirty()
        except Exception as exc:
            self.calc_result_var.set(t("notes.calc_result", val=str(exc)))
