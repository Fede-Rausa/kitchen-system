"""
CTkSearchableComboBox
======================
A CTkComboBox-like widget for customtkinter that filters its dropdown
list live as the user types in the entry field.

Usage:
    combo = CTkSearchableComboBox(
        master,
        values=["Apple", "Banana", "Cherry", ...],
        command=lambda choice: print("selected:", choice),
    )
    combo.pack(padx=20, pady=20)
"""

import customtkinter as ctk


class CTkSearchableComboBox(ctk.CTkFrame):
    def __init__(
        self,
        master,
        values=None,
        width=200,
        height=28,
        dropdown_height=160,
        placeholder_text="",
        command=None,
        case_sensitive=False,
        **entry_kwargs,
    ):
        super().__init__(master, fg_color="transparent")

        self.values = list(values) if values else []
        self.filtered_values = list(self.values)
        self.command = command
        self.dropdown_height = dropdown_height
        self.width = width
        self.case_sensitive = case_sensitive

        self._dropdown = None          # CTkToplevel, only exists while open
        self._scroll_frame = None
        self._item_widgets = []
        self._suppress_trace = False
        self._suppress_focus_open = False

        # --- layout: entry + small arrow button, side by side ---
        self.grid_columnconfigure(0, weight=1)

        self.entry_var = ctk.StringVar()
        self.entry = ctk.CTkEntry(
            self,
            width=width,
            height=height,
            placeholder_text=placeholder_text,
            textvariable=self.entry_var,
            **entry_kwargs,
        )
        self.entry.grid(row=0, column=0, sticky="ew")

        self.arrow_button = ctk.CTkButton(
            self,
            text="▼",
            width=height,
            height=height,
            command=self._toggle_dropdown,
        )
        self.arrow_button.grid(row=0, column=1, padx=(4, 0))

        # --- events ---
        self.entry_var.trace_add("write", self._on_text_changed)
        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<Down>", self._focus_first_item)
        self.entry.bind("<Escape>", lambda e: self._close_dropdown())
        self.entry.bind("<Return>", self._on_return)

        # close dropdown on click outside, window focus loss, minimize, or move
        top = self.winfo_toplevel()
        top.bind("<Button-1>", self._on_click_outside, add="+")
        top.bind("<FocusOut>", self._on_toplevel_focus_out, add="+")
        top.bind("<Unmap>", lambda e: self._close_dropdown(), add="+")
        top.bind("<Configure>", lambda e: self._close_dropdown(), add="+")
        self.bind("<Destroy>", lambda e: self._close_dropdown())

    # ------------------------------------------------------------------ #
    # Public API (mirrors a subset of CTkComboBox)
    # ------------------------------------------------------------------ #
    def get(self):
        return self.entry_var.get()

    def set(self, value):
        self._suppress_trace = True
        try:
            self.entry_var.set(value)
            self._refresh_filter()
        finally:
            self._suppress_trace = False

    def configure_values(self, values):
        """Replace the full list of selectable values."""
        self.values = list(values)
        self._refresh_filter()

    # ------------------------------------------------------------------ #
    # Filtering
    # ------------------------------------------------------------------ #
    def _on_text_changed(self, *args):
        self._refresh_filter()
        if not self._suppress_trace and self._dropdown is None and self.winfo_ismapped():
            self._open_dropdown()

    def _refresh_filter(self):
        text = self.entry_var.get()
        if not self.case_sensitive:
            text = text.lower()

        if text == "":
            self.filtered_values = list(self.values)
        else:
            def norm(v):
                return v if self.case_sensitive else v.lower()
            self.filtered_values = [v for v in self.values if text in norm(v)]

        if self._dropdown is not None:
            self._populate_list()

    # ------------------------------------------------------------------ #
    # Dropdown window management
    # ------------------------------------------------------------------ #
    def _toggle_dropdown(self):
        if self._dropdown is None:
            self.filtered_values = list(self.values)
            self._open_dropdown()
            self._suppress_focus_open = True
            self.entry.focus_set()
            self.after_idle(lambda: setattr(self, "_suppress_focus_open", False))
        else:
            self._close_dropdown()

    def _on_focus_in(self, event=None):
        if not self._suppress_focus_open and self._dropdown is None and self.winfo_ismapped():
            self._open_dropdown()

    def _on_toplevel_focus_out(self, event=None):
        if self._dropdown is None:
            return
        try:
            focused = self.winfo_toplevel().focus_get()
            if focused is not None and focused.winfo_toplevel() in (self.winfo_toplevel(), self._dropdown):
                return
        except Exception:
            pass
        self._close_dropdown()

    def _open_dropdown(self):
        if self._dropdown is not None or not self.winfo_ismapped():
            return

        self.update_idletasks()
        entry_x = self.entry.winfo_rootx()
        entry_y = self.entry.winfo_rooty()
        entry_height = self.entry.winfo_height()
        total_width = self.entry.winfo_width() + self.arrow_button.winfo_width() + 4

        x, y, drop_height = self._compute_dropdown_geometry(
            entry_x, entry_y, entry_height
        )

        self._dropdown = ctk.CTkToplevel(self)
        self._dropdown.transient(self.winfo_toplevel())
        self._dropdown.overrideredirect(True)          # no title bar / borders
        self._dropdown.geometry(f"{total_width}x{drop_height}+{x}+{y}")
        try:
            # keep the popup from stealing focus/taskbar entry on some platforms
            self._dropdown.attributes("-alpha", 0.98)
        except Exception:
            pass

        self._scroll_frame = ctk.CTkScrollableFrame(
            self._dropdown,
            width=total_width - 16,
            height=drop_height - 10,
            fg_color=("gray90", "gray17"),
        )
        self._scroll_frame.pack(fill="both", expand=True, padx=2, pady=2)

        self._populate_list()

    def _compute_dropdown_geometry(self, entry_x, entry_y, entry_height):
        """Decide whether the dropdown should open below or above the entry,
        based on how much screen space is available on each side, and shrink
        it if neither side has room for the full requested height.

        Returns (x, y, height) for the CTkToplevel geometry.
        """
        screen_height = self.winfo_screenheight()
        gap = 2
        above_gap = 40
        min_height = 60  # never shrink the popup smaller than this

        space_below = screen_height - (entry_y + entry_height) - gap
        space_above = entry_y - gap

        fits_below = space_below >= self.dropdown_height
        fits_above = space_above >= self.dropdown_height

        if fits_below or (not fits_above and space_below >= space_above):
            # Prefer opening below: either it fully fits, or neither side
            # fully fits and below still has more (or equal) room.
            height = min(self.dropdown_height, max(space_below, min_height))
            y = entry_y + entry_height + gap
        else:
            # Open above instead, growing upward from the entry.
            height = min(self.dropdown_height, max(space_above, min_height))
            y = entry_y - height - gap - above_gap

        return entry_x, y, height

    def _close_dropdown(self, event=None):
        if self._dropdown is not None:
            self._dropdown.destroy()
            self._dropdown = None
            self._scroll_frame = None
            self._item_widgets = []

    def _on_click_outside(self, event):
        if self._dropdown is None:
            return
        w = event.widget
        # Walk up widget ancestry to see if the click landed inside
        # the entry, the arrow button, or the dropdown itself.
        try:
            if w is self.entry or w is self.arrow_button:
                return
            top_of_click = w.winfo_toplevel()
            if top_of_click is self._dropdown:
                return
        except Exception:
            pass
        self._close_dropdown()

    # ------------------------------------------------------------------ #
    # Populating the scrollable list
    # ------------------------------------------------------------------ #
    def _populate_list(self):
        for widget in self._item_widgets:
            widget.destroy()
        self._item_widgets = []

        if not self.filtered_values:
            lbl = ctk.CTkLabel(
                self._scroll_frame, text="No matches", text_color="gray50"
            )
            lbl.pack(fill="x", pady=4, padx=4)
            self._item_widgets.append(lbl)
            return

        for value in self.filtered_values:
            btn = ctk.CTkButton(
                self._scroll_frame,
                text=value,
                anchor="w",
                fg_color="transparent",
                text_color=("black", "white"),
                hover_color=("gray75", "gray28"),
                command=lambda v=value: self._select(v),
            )
            btn.pack(fill="x", pady=1)
            btn.bind("<Return>", lambda e, v=value: self._select(v))
            self._item_widgets.append(btn)

    def _select(self, value):
        self.set(value)
        self._close_dropdown()
        self._suppress_focus_open = True
        self.entry.focus_set()
        self.after_idle(lambda: setattr(self, "_suppress_focus_open", False))
        if self.command:
            self.command(value)

    def _focus_first_item(self, event=None):
        if self._dropdown is None:
            self._open_dropdown()
        if self._item_widgets:
            self._item_widgets[0].focus_set()

    def _on_return(self, event=None):
        # If exactly one match remains, select it on Enter.
        if len(self.filtered_values) == 1:
            self._select(self.filtered_values[0])


# ----------------------------------------------------------------------- #
# Demo
# ----------------------------------------------------------------------- #
# if __name__ == "__main__":
#     ctk.set_appearance_mode("dark")
#     ctk.set_default_color_theme("blue")

#     app = ctk.CTk()
#     app.title("Searchable ComboBox demo")
#     app.geometry("400x300")

#     fruits = [
#         "Apple", "Apricot", "Banana", "Blackberry", "Blueberry",
#         "Cherry", "Coconut", "Cranberry", "Date", "Dragonfruit",
#         "Fig", "Grape", "Grapefruit", "Guava", "Kiwi",
#         "Lemon", "Lime", "Lychee", "Mango", "Melon",
#         "Nectarine", "Orange", "Papaya", "Peach", "Pear",
#         "Pineapple", "Plum", "Pomegranate", "Raspberry", "Strawberry",
#     ]

#     label = ctk.CTkLabel(app, text="Pick a fruit:")
#     label.pack(padx=20, pady=(30, 5), anchor="w")

#     combo = CTkSearchableComboBox(
#         app,
#         values=fruits,
#         width=250,
#         placeholder_text="Type to search...",
#         command=lambda choice: result_label.configure(text=f"Selected: {choice}"),
#     )
#     combo.pack(padx=20, pady=5, anchor="w")

#     result_label = ctk.CTkLabel(app, text="Selected: (none)")
#     result_label.pack(padx=20, pady=20, anchor="w")

#     app.mainloop()