# FLOW: navbar -> PlaceholderScreen.tkraise (informational screen for upcoming phases)

import customtkinter as ctk
from ks.i18n.translator import t


class PlaceholderScreen(ctk.CTkFrame):
    """Clean guided placeholder for modules scheduled in later phases."""

    def __init__(self, master, screen_label: str, phase_label: str, project_name: str, table_count: int):
        """Build a centered informational placeholder screen. In: master, screen_label (str), phase_label (str), project_name (str), table_count (int). Out: None."""
        super().__init__(master)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        card = ctk.CTkFrame(self, corner_radius=8)
        card.grid(row=0, column=0, padx=24, pady=24)
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            card,
            text=t("placeholder.title"),
            font=("Segoe UI", 18, "bold"),
        ).grid(row=0, column=0, padx=24, pady=(20, 8))

        ctk.CTkLabel(
            card,
            text=t("placeholder.message", screen=screen_label, phase=phase_label),
            font=("Segoe UI", 13),
        ).grid(row=1, column=0, padx=24, pady=6)

        ctk.CTkLabel(
            card,
            text=t("placeholder.active_project", project=project_name, tables=table_count),
            font=("Segoe UI", 11),
            text_color=("gray40", "gray65"),
        ).grid(row=2, column=0, padx=24, pady=(6, 20))
