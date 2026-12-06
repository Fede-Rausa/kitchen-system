import customtkinter as ctk
from ks.ctk_items.ctk_searchbar import CTkSearchableComboBox

class confirm_panel(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent)

        self.parent = parent

        padding_y = 4
        padding_x = 4
        self.grid_columnconfigure((0, 1), weight=1)

        self.mode_options = ['new invoice', 'change invoice by id']
        self.mode_dropdown = ctk.CTkComboBox(self, values=self.mode_options, state='readonly',
                                             command=self.select_mode)
        self.mode_dropdown.set(self.mode_options[0])
        self.mode_dropdown.grid(row=0, column=0, sticky='ew')

        ## section for new invoice

        self.container_new = ctk.CTkFrame(self)
        self.container_new.grid(row=0, column=1, sticky='ew')
        self.container_new.columnconfigure([0,1], weight=1)

        self.confirm_button = ctk.CTkButton(
            self.container_new,
            text='CONFIRM',
            command=self.confirm_invoice,
            fg_color="#fb0047"
        )
        self.confirm_button.grid(row=0, column=0, pady=padding_y, padx=(padding_x, 2), sticky='ew')

        self.clear_button = ctk.CTkButton(
            self.container_new,
            text='CLEAR',
            command=self.clear_invoice,
            fg_color="#009ffb"
        )
        self.clear_button.grid(row=0, column=1, pady=padding_y, padx=(2, padding_x), sticky='ew')

        ## section for old invoice

        self.container_old = ctk.CTkFrame(self)
        self.container_old.grid(row=0, column=1, sticky='ew')
        self.container_old.columnconfigure([0,1,2,3], weight=1)

        ctk.CTkLabel(self.container_old, text='select invoice:').grid(row=0, column=0)
        self.old_invoices = [str(i).rjust(3, '0') for i in self.parent.dc.get_invoice_ids()]
        self.invoice_dropdown = CTkSearchableComboBox(self.container_old, values=self.old_invoices)
        self.invoice_dropdown.grid(row=0, column=1, sticky='ew')

        self.autofill_btn = ctk.CTkButton(self.container_old, text='AUTOFILL BY ID', command=self.select_old_invoice)
        self.autofill_btn.grid(row=0, column=2, sticky='ew')

        self.update_btn = ctk.CTkButton(self.container_old, text='UPDATE INVOICE', command=self.clear_invoice)
        self.update_btn.grid(row=0, column=3, sticky='ew')

        self.delete_btn = ctk.CTkButton(self.container_old, text='DELETE INVOICE', command=self.clear_invoice)
        self.delete_btn.grid(row=0, column=4, sticky='ew')

        self.container_old.grid_forget()



    def select_mode(self, arg):
        if arg == self.mode_options[0]:
            self.container_old.grid_forget()
            self.container_new.grid(row=0, column=1, sticky='ew')
        elif arg == self.mode_options[1]:
            self.container_new.grid_forget()
            self.container_old.grid(row=0, column=1, sticky='ew')


    def confirm_invoice(self):
        print(self.parent.invoice_panel.get_invoice())


    def clear_invoice(self):
        self.parent.invoice_panel.clear()
        self.parent.order_panel.clear()
        self.parent.compute_base_price()
        

    def select_old_invoice(self):
        selected_invoice_id = self.invoice_dropdown.get()
        if selected_invoice_id:
            invoice, order = self.parent.dc.get_invoice_by_id(int(selected_invoice_id))
            if isinstance(invoice, list):
                print('invoices found with this id:', len(invoice))
                invoice = invoice[0]

            if invoice is not None:
                self.parent.invoice_panel.set_invoice(invoice)
                self.parent.order_panel.set_order(order)
                self.parent.compute_base_price()
            else:
                print("Invoice not found.")

