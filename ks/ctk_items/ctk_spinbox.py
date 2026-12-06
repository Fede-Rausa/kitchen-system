import customtkinter as ctk


class CTkSpinbox(ctk.CTkFrame):
    def __init__(self, master, text='CTkSpinbox', value=0, min_value=0, 
                 max_value=100, step_value=1, sep=': ', callback_fun=None, ndigits = None):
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
        self.grid_columnconfigure((0, 2), weight=0)  # buttons don't expand
        self.grid_columnconfigure(1, weight=1)  # entry expands

        self.plusq = ctk.CTkButton(master=self, text='+', width=30, height=30,
                              command=lambda x=self.step : self.add(x))
        self.label = ctk.CTkLabel(master=self, text = self.text + self.sep)
        self.entry = ctk.CTkEntry(master=self, width=90)
        self.minusq = ctk.CTkButton(master=self, text='-', width=30, height=30,
                               command=lambda x=-1*self.step : self.add(x))

        self.set_entry()

        self.plusq.grid(row=0, column=0, padx=(10, 0), pady=0)
        self.label.grid(row=0, column=1, padx=(2,0), pady=5)
        self.entry.grid(row=0, column=2, padx=(0,2), pady=5)
        self.minusq.grid(row=0, column=3, padx=(0,10), pady=0)

    def add(self, x):
        self.count = float(self.entry.get())
        self.count += x
        if self.count < self.min:
            self.count = self.min
        if self.count > self.max:
            self.count = self.max
        self.set_entry()
        self.callback_fun()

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

def count_digits(my_float):
    tf = str(my_float)
    if '.' in tf:
        return tf[::-1].find('.')
    else:
        return 0
