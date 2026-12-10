# FLOW: navbar menu clicks -> app.show_screen / app.show_project_session / app.quit

from CTkMenuBarPlus import CTkMenuBar, CustomDropdownMenu
from ks.i18n.translator import t


class navbar(CTkMenuBar):
    """Top navigation bar matching the Module 0 navigation map."""

    def __init__(self, master, windict: dict):
        """Build top navbar with Project menu, main screens and Analysis submenu. In: master (App), windict (dict[str, CTkFrame]). Out: None."""
        super().__init__(master)
        self.app = master

        # 1. Project dropdown (Open/Switch, General Settings, Quit)
        proj_btn = self.add_cascade(t("nav.project"))
        proj_menu = CustomDropdownMenu(widget=proj_btn)
        proj_menu.add_option(t("nav.project.switch"), command=self.app.show_project_session)
        if "settings" in windict:
            proj_menu.add_option(
                t("nav.project.settings"),
                command=lambda: self.app.show_screen("settings"),
            )
        proj_menu.add_option(t("nav.project.quit"), command=self.app.quit)

        # 2. Direct top-level screens
        direct_items = [
            ("cassa", "nav.cassa"),
            ("dimensions", "nav.dimensions"),
            ("printer", "nav.printer"),
            ("notebook", "nav.notebook"),
            ("export", "nav.export"),
        ]
        for key, label_key in direct_items:
            if key in windict:
                self.add_cascade(
                    t(label_key),
                    postcommand=lambda k=key: self.app.show_screen(k),
                )

        # 3. Analysis dropdown (SQL, Plot, ML)
        analysis_btn = self.add_cascade(t("nav.analysis"))
        analysis_menu = CustomDropdownMenu(widget=analysis_btn)
        for key, label_key in (
            ("sql", "nav.analysis.sql"),
            ("plot", "nav.analysis.plot"),
            ("ml", "nav.analysis.ml"),
        ):
            if key in windict:
                analysis_menu.add_option(
                    t(label_key),
                    command=lambda k=key: self.app.show_screen(k),
                )
