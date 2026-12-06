    


import customtkinter as ctk
from ks.ctk_items.ctk_spinbox import CTkSpinbox
import re


class RemainderBox(ctk.CTkToplevel):
    def __init__(self, master):
        parent = master.winfo_toplevel() if master is not None else None
        super().__init__(parent)

        self.master = master
        self.geometry("200x250")
        self.title("Remainder Calculator")
        # Keep the native Windows title-bar controls, including minimize.
        #self.resizable(True, True)
        self.lift()
        self.focus_force()

        self.grid_columnconfigure(0, weight=1)

        self.price_var = self.master.invoice_panel.base_price_var
        self.remainder = ctk.StringVar(self, value='0')

        #ctk.CTkLabel(self, text="Remainder Calculator").grid(row=0, column=0, padx=20, pady=20, sticky='news')

        self.given_amount = CTkSpinbox(self, text='Given', value=0, step_value=1, ndigits=2, max_value=10000, callback_fun=self.compute_remainder)
        self.given_amount.entry.configure(width=70)
        self.given_amount.grid(row=1, column=0, sticky='ew')

        container1 = ctk.CTkFrame(self)
        container1.grid(row=3, column=0, sticky='news')

        container1.grid_columnconfigure(0, weight=1)
        container1.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(container1, text='Price: ').grid(row=0, column=0)
        self.price_label = ctk.CTkLabel(container1, textvariable=self.price_var)
        self.price_label.grid(row=0, column=1)

        ctk.CTkLabel(container1, text='Remainder: ').grid(row=1, column=0)
        self.rem_label = ctk.CTkLabel(container1, textvariable = self.remainder)
        self.rem_label.grid(row=1, column=1)

        container2 = ctk.CTkFrame(self)
        container2.grid(row=4, column=0, sticky='news')


        #ctk.CTkButton(container2, text='100', command=lambda v=100 : self.print_value(v)).grid(row=0, column=0)
        ctk.CTkButton(container2,width=30, text='50', command=lambda v=50 : self.add_value(v)).grid(row=0, column=0, padx=2, pady=2)
        ctk.CTkButton(container2,width=30, text='20', command=lambda v=20 : self.add_value(v)).grid(row=0, column=1, padx=2, pady=2)
        ctk.CTkButton(container2,width=30, text='10', command=lambda v=10 : self.add_value(v)).grid(row=0, column=2, padx=2, pady=2)
        ctk.CTkButton(container2,width=30, text='5', command=lambda v=5 : self.add_value(v)).grid(row=1, column=0, padx=2, pady=2)
        ctk.CTkButton(container2,width=30, text='2', command=lambda v=2 : self.add_value(v)).grid(row=1, column=1, padx=2, pady=2)
        ctk.CTkButton(container2,width=30, text='1', command=lambda v=1 : self.add_value(v)).grid(row=1, column=2, padx=2, pady=2)
        ctk.CTkButton(container2,width=30, text='0.5', command=lambda v=0.5 : self.add_value(v)).grid(row=2, column=0, padx=2, pady=2)
        ctk.CTkButton(container2,width=30, text='0.2', command=lambda v=0.2 : self.add_value(v)).grid(row=2, column=1, padx=2, pady=2)
        ctk.CTkButton(container2,width=30, text='0.1', command=lambda v=0.1 : self.add_value(v)).grid(row=2, column=2, padx=2, pady=2)


        ctk.CTkButton(self, width = 90, text='Compute', command=self.compute_remainder).grid(row=5, column=0, sticky='news', pady=2)
        ctk.CTkButton(self, width = 90, text='Reset', command=self.reset_amount).grid(row=6, column=0, sticky='news')


    def add_value(self, value):
        self.given_amount.add(value)
        self.compute_remainder()


    def compute_remainder(self):
        res = self.given_amount.get() - self.clean_price()
        self.remainder.set(str(res))


    def clean_price(self):
        price = float(re.findall(r"[\d\.]+", self.price_var.get())[0])
        return price
    
    def reset_amount(self):
        self.given_amount.set(0)
        self.compute_remainder()
