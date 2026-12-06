
import customtkinter as ctk
import polars as pl
from ks.ctk_items.ctk_spinbox import CTkSpinbox
from ks.ks_ui.ks_order_spinqty import order_spinbox_panel
from ks.ks_ui.ks_invoice_panel import invoice_panel
from ks.datacenter.ks_datacenter import datacenter
from ks.datacenter.ks_general_settings import settings
from ks.ks_ui.ks_confirm_panel import confirm_panel
from ks.ks_ui.ks_remainder import RemainderBox


class cassa(ctk.CTkFrame):
    def __init__(self, master):

        super().__init__(master)

        '''
        widget e funzioni della cassa :

        - mode button
        => tipo di cassa (chiama funzione che distrugge e crea gli widget della cassa)
        - full spinbox panel (grouped by category) 
        => dizionario delle quantità ordinate
        - buttons panel => buttons grid (coloured by category) , spinbox selected (with notes per order) 
        => dizionario delle quantità ordinate
        - details panel (form di dati, richiede la variabile di ambiente id)
        => autofilled session id, autofilled event (label), autofilled invoice id (incremental number), 
        nome cliente, tavolo, metodo di pagamento, note ordine, ora corrente, data corrente
        - price panel
        => autofilled total price (richiede dizionario delle quantità ordinate), 
        free discount, free donation, autofilled total discount, autofilled final price


        '''

        self.dc = datacenter() 
        self.settings = settings()

        self.products = self.dc.database['products']['prod_name'].to_list()

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.container = ctk.CTkFrame(self)
        self.container.parent = self
        self.container.grid(row=0, column=0, sticky='news')

        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_columnconfigure(1, weight=0)
        

        self.order_panel = order_spinbox_panel(self.container)
        self.order_panel.grid(row=0, column=0, sticky='nsew', padx=(0, 8), pady=(0, 8))#.pack(side='left', expand=True, fill="both")

        self.invoice_panel = invoice_panel(self.container)
        self.invoice_panel.grid(row=0, column=1, sticky='nsew', padx=(0, 8), pady=(0, 8))#.pack(side='left', expand=True, fill="both")

        self.confirm_panel = confirm_panel(self)
        self.confirm_panel.grid(row=1, column=0, sticky='ew', padx=(0, 8), pady=(0, 8))


        #self.remainder_panel = RemainderBox(self)
        self.remainder_panel = None #when the button open is pressed it checks if this attribute is None


        print(self.products)
        #print(self.compute_base_price())

    def open_remainder(self):
        """Open the remainder calculator, recreating it after it is closed."""
        if self.remainder_panel is None or not self.remainder_panel.winfo_exists():
            self.remainder_panel = RemainderBox(self)
        else:
            self.remainder_panel.deiconify()
            self.remainder_panel.lift()
            self.remainder_panel.focus_force()

    def compute_base_price(self):

        order = self.order_panel.get_order()

        prices = self.order_panel.prices

        base_price = 0
        for prod in order.keys():
            if order[prod] > 0:
                base_price += prices[prod] * order[prod]

        self.invoice_panel.base_price_var.set(self.settings.settings['currency'] + ' ' + str(base_price))
        

