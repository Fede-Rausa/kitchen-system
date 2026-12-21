"""Kitchen System desktop application entrypoint (Phase 1 modular architecture)."""

from pathlib import Path
import customtkinter as ctk
from CTkMessagebox import CTkMessagebox
from ks.datacenter.app_config import load_app_config, save_app_config
from ks.datacenter.ks_datacenter import Datacenter
from ks.datacenter.ks_general_settings import ProjectSettings, UnreadableSettingsError
from ks.i18n.translator import load_language, t
from ks.ui.ks_cassa import CassaScreen
from ks.ui.ks_dimensions import DimensionsScreen
from ks.ui.ks_export import ExportScreen
from ks.ui.ks_navbar import navbar
from ks.ui.ks_placeholder import PlaceholderScreen
from ks.ui.ks_printer import PrinterEditorScreen
from ks.ui.ks_projects import ProjectSessionScreen
from ks.ui.ks_settings import GeneralSettingsScreen
from ks.ui.ks_texteditor import NotebookScreen


class App(ctk.CTk):
    """Root application managing global config, active project session and screens."""

    def __init__(self):
        """Initialize the main window and show the startup Project Manager screen. In: none. Out: None."""
        super().__init__()
        self.app_config = load_app_config()
        load_language(self.app_config.get("language", "it"))

        self.title(t("app.title"))
        self.geometry("1200x750")
        self.minsize(960, 620)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.active_project_dir: Path | None = None
        self.project_settings: ProjectSettings | None = None
        self.dc: Datacenter | None = None
        self.navbar = None
        self.container = None
        self.screen_factories: dict[str, callable] = {}
        self.screens: dict[str, ctk.CTkFrame] = {}

        self.show_project_session()

    def clear_workspace(self) -> None:
        """Destroy active navbar and screen container before rebuilding. In: none. Out: None."""
        if self.navbar is not None:
            self.navbar.destroy()
            self.navbar = None
        if self.container is not None:
            self.container.destroy()
            self.container = None
        self.screen_factories = {}
        self.screens = {}

    def show_project_session(self) -> None:
        """Display the startup Project Manager screen (no active project). In: none. Out: None."""
        self.clear_workspace()
        self.active_project_dir = None
        self.project_settings = None
        self.dc = None
        self.title(t("app.title"))

        self.container = ctk.CTkFrame(self)
        self.container.pack(fill="both", expand=True)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        session_screen = ProjectSessionScreen(self.container, self)
        session_screen.grid(row=0, column=0, sticky="nsew")
        self.screens["projects"] = session_screen

    def open_project(self, project_dir: Path | str, initial_screen: str = "cassa") -> None:
        """Load a project's settings and datacenter, then mount the project workspace. In: project_dir (Path|str), initial_screen (str). Out: None."""
        path = Path(project_dir)
        try:
            settings = ProjectSettings(path)
        except UnreadableSettingsError:
            CTkMessagebox(
                title=t("common.error"),
                message="Impossibile aprire il progetto: il file delle impostazioni non è leggibile. Il file non è stato modificato.",
                icon="cancel",
            )
            return

        self.active_project_dir = path
        self.project_settings = settings
        self.dc = Datacenter(path, separator=self.project_settings.get("csv_separator", ";"))

        self.app_config["last_opened_project"] = path.name
        save_app_config(self.app_config)

        ctk.set_appearance_mode(self.project_settings.get("appearance_mode", "dark"))
        ctk.set_default_color_theme(self.project_settings.get("color_theme", "blue"))
        self.build_project_workspace(initial_screen=initial_screen)

    def build_project_workspace(self, initial_screen: str = "cassa") -> None:
        """Build navbar and lazy screen factories for the active project, mounting only initial_screen. In: initial_screen (str). Out: None."""
        self.clear_workspace()
        proj_name = self.active_project_dir.name if self.active_project_dir else ""
        self.title(f"{t('app.title')} — {proj_name}")

        self.container = ctk.CTkFrame(self)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        table_count = len(self.dc.database) if self.dc else 0
        self.screen_factories = {
            "cassa": lambda: CassaScreen(self.container, self),
            "dimensions": lambda: DimensionsScreen(self.container, self),
            "settings": lambda: GeneralSettingsScreen(self.container, self),
            "printer": lambda: PrinterEditorScreen(self.container, self),
            "notebook": lambda: NotebookScreen(self.container, self),
            "export": lambda: ExportScreen(self.container, self),
            "sql": lambda: PlaceholderScreen(self.container, t("nav.analysis.sql"), "Fase 4 (M9)", proj_name, table_count),
            "plot": lambda: PlaceholderScreen(self.container, t("nav.analysis.plot"), "Fase 4 (M10)", proj_name, table_count),
            "ml": lambda: PlaceholderScreen(self.container, t("nav.analysis.ml"), "Fase 4 (M11)", proj_name, table_count),
        }

        self.navbar = navbar(self, self.screen_factories)
        self.container.pack(fill="both", expand=True)
        self.show_screen(initial_screen if initial_screen in self.screen_factories else "cassa")

    def show_screen(self, key: str) -> None:
        """Instantiate on demand (if needed) and raise the requested screen to the front. In: key (str). Out: None."""
        if key not in self.screens and key in self.screen_factories:
            frame = self.screen_factories[key]()
            frame.grid(row=0, column=0, sticky="nsew")
            self.screens[key] = frame
        if key in self.screens:
            screen = self.screens[key]
            if hasattr(screen, "refresh_receipt_templates"):
                screen.refresh_receipt_templates()
            screen.tkraise()

    def on_dimensions_updated(self) -> None:
        """Refresh Dimensions lookups and the Cassa screen immediately when any dimension table changes. In: none. Out: None."""
        dims = self.screens.get("dimensions")
        if dims is not None and hasattr(dims, "refresh_tabs"):
            dims.refresh_tabs()
        cassa = self.screens.get("cassa")
        if cassa is not None and hasattr(cassa, "reload_catalog"):
            cassa.reload_catalog()

    def on_currency_updated(self) -> None:
        """Update currency symbols in Cassa and Dimensioni without rebuilding the workspace or losing unsaved state. In: none. Out: None."""
        dims = self.screens.get("dimensions")
        if dims is not None and hasattr(dims, "refresh_currency"):
            dims.refresh_currency()
        cassa = self.screens.get("cassa")
        if cassa is not None and hasattr(cassa, "update_currency"):
            cassa.update_currency()

    def set_language(self, lang: str, stay_on: str | None = None) -> None:
        """Persist a new UI language and rebuild the active screen. In: lang (str), stay_on (str|None). Out: None."""
        active_lang = load_language(lang)
        self.app_config["language"] = active_lang
        save_app_config(self.app_config)
        if self.active_project_dir is not None:
            self.build_project_workspace(initial_screen=stay_on or "cassa")
        else:
            self.show_project_session()

    def set_projects_base_dir(self, folder: str) -> None:
        """Update and persist the projects base directory. In: folder (str). Out: None."""
        self.app_config["projects_base_dir"] = folder
        save_app_config(self.app_config)

    def set_colortheme(self, theme: str = "blue", stay_on: str = "settings") -> None:
        """Apply a CustomTkinter color theme and rebuild the workspace. In: theme (str), stay_on (str). Out: None."""
        ctk.set_default_color_theme(theme)
        if self.active_project_dir is not None:
            self.build_project_workspace(initial_screen=stay_on)
        else:
            self.show_project_session()


if __name__ == "__main__":
    app = App()
    app.mainloop()
