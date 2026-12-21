import math
import re
import customtkinter as ctk


class CTkSpinbox(ctk.CTkFrame):
    def __init__(self, master, text='CTkSpinbox', value=0, min_value=0, 
                 max_value=100, step_value=1, sep=': ', callback_fun=None, ndigits = None,
                 entry_width=54):
        super().__init__(master)

        if callback_fun is None:
            self.callback_fun = lambda: None
        else:
            self.callback_fun = callback_fun
        self.default = value
        self.count = value
        self.min = min_value
        self.max = max_value
        self.step = step_value
        self.text = text
        self.sep = sep
        if ndigits is None:
            self.ndigits = count_digits(self.step)
        else:
            self.ndigits = ndigits
        self.grid_columnconfigure((0, 2, 3), weight=0)  # buttons and entry don't expand
        self.grid_columnconfigure(1, weight=1)  # label expands and wraps

        self.plusq = ctk.CTkButton(master=self, text='+', width=30, height=30,
                              command=lambda x=self.step : self.add(x))
        self.label = ctk.CTkLabel(master=self, text=self.text + self.sep, anchor="w", justify="left")
        self.entry = ctk.CTkEntry(master=self, width=entry_width, justify="center")
        self.minusq = ctk.CTkButton(master=self, text='-', width=30, height=30,
                               command=lambda x=-1*self.step : self.add(x))

        self.set_entry()

        self.plusq.grid(row=0, column=0, padx=(6, 2), pady=4)
        self.label.grid(row=0, column=1, padx=(6, 6), pady=4, sticky="ew")
        self.entry.grid(row=0, column=2, padx=(0, 4), pady=4)
        self.minusq.grid(row=0, column=3, padx=(0, 6), pady=4)
        self.label.bind("<Configure>", self._on_label_resize)
        self.entry.bind("<KeyRelease>", lambda _e: self.callback_fun())

    def _on_label_resize(self, event) -> None:
        """Adjust wraplength dynamically so long labels wrap instead of clipping. In: event (Configure). Out: None."""
        if event.width > 20:
            self.label.configure(wraplength=event.width - 4)

    def add(self, x):
        raw = self.entry.get().strip()
        try:
            val = float(raw)
            if math.isfinite(val):
                self.count = val
        except ValueError:
            pass
        self.count += x
        if self.count < self.min:
            self.count = self.min
        if self.count > self.max:
            self.count = self.max
        self.set_entry()
        self.callback_fun()

    def parse_int(self) -> int | None:
        """Parse entry text as an integer within [self.min, self.max], returning None if invalid without modifying entry. In: none. Out: int | None."""
        raw = self.entry.get().strip()
        if not re.fullmatch(r"[+-]?\d+", raw):
            return None
        val = int(raw)
        if val < int(self.min) or val > int(self.max):
            return None
        return val

    def set_entry(self):
        if self.count.is_integer():
            val = str(int(self.count))
        else:
            val = str(round(self.count, ndigits=self.ndigits))
        self.entry.delete(0, "end")
        self.entry.insert(0, val)

    def reset(self):
        self.count = self.default
        self.set_entry()

    def get(self):
        self.count = float(self.entry.get())
        return self.count
    
    def set(self, value):
        self.count = value
        self.set_entry()

    def set_text(self, text: str) -> None:
        """Update spinbox label text in place without altering quantity. In: text (str). Out: None."""
        self.text = text
        self.label.configure(text=self.text + self.sep)

def count_digits(my_float):
    tf = str(my_float)
    if '.' in tf:
        return tf[::-1].find('.')
    else:
        return 0
