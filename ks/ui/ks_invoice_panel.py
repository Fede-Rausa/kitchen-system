import customtkinter as ctk
from ks.ctk_items.ctk_date_picker import CTkDatePicker
from datetime import datetime
import re

class invoice_panel(ctk.CTkScrollableFrame):
    def __init__(self, parent):
        super().__init__(parent)

        padding_y = 3
        padding_x = 6

        self.parent = parent.parent
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(self, text='INVOICE DETAILS').grid(row=0, column=0, sticky='ew', pady=(6, padding_y), padx=padding_x)
        self.container = ctk.CTkFrame(self)
        self.container.grid(row=1, column=0, sticky='ew', padx=padding_x, pady=(0, 6))
        self.container.grid_columnconfigure(1, weight=1)
        
        r = 0 
        #ctk.CTkLabel(self.container, text = 'session id').grid(row=r, column=0, sticky='ew', pady = padding_y)
        #self.session_id_var = ctk.StringVar(self, value=self.parent.dc.next_session_id()) #activated only once, when the app starts
        #self.session_id_label = ctk.CTkLabel(self.container, textvariable = self.session_id_var)
        #self.session_id_label.grid(row=r, column=1, sticky='ew', pady = padding_y, padx=padding_x)

        r += 1
        ctk.CTkLabel(self.container, text = 'invoice id').grid(row=r, column=0, sticky='ew', pady = padding_y)
        #self.invoice_id_var = ctk.StringVar(self, value=self.parent.dc.next_invoice_id()) 
        #self.invoice_id_label = ctk.CTkLabel(self.container, textvariable = self.invoice_id_var)
        self.invoice_id_label = ctk.CTkEntry(self.container, width=5)
        self.invoice_id_label.insert(0, str(self.parent.dc.next_invoice_id()))
        self.invoice_id_label.grid(row=r, column=1, sticky='ew', pady = padding_y, padx=padding_x)

        r += 1
        ctk.CTkLabel(self.container, text = 'customer name').grid(row=r, column=0, sticky='ew')
        self.customer_name = ctk.CTkEntry(self.container, width=5, placeholder_text='name to call')
        self.customer_name.grid(row=r, column=1, sticky='ew', pady = padding_y, padx=padding_x)

        r += 1
        ctk.CTkLabel(self.container, text = 'payment method').grid(row=r, column=0, sticky='ew', pady = padding_y)
        self.payment_options = ['Cash', 'PayPal', 'Satispay', 'Bancomat/Visa']
        self.payment_method_dropdown = ctk.CTkComboBox(self.container, 
                                                       values = self.payment_options,
                                                       state='readonly')
        self.payment_method_dropdown.set(self.payment_options[0])
        self.payment_method_dropdown.grid(row=r, column=1, sticky='ew', pady = padding_y, padx=padding_x)
        
        r += 1
        ctk.CTkLabel(self.container, text = 'delivery mode').grid(row=r, column=0, sticky='ew', pady = padding_y)
        self.delivery_options = ['SelfService', 'TableService', 'TakeAway', 'HomeDelivery']
        self.delivery_dropdown = ctk.CTkComboBox(self.container, 
                                                       values = self.delivery_options,
                                                       state='readonly')
        self.delivery_dropdown.set(self.delivery_options[0])
        self.delivery_dropdown.grid(row=r, column=1, sticky='ew', pady = padding_y, padx=padding_x)

        r += 1
        ctk.CTkLabel(self.container, text = 'table id').grid(row=r, column=0, sticky='ew', pady = padding_y)
        self.table_number_options = [str(i+1).rjust(2, '0') for i in range(300)]
        self.table_number_dropdown = ctk.CTkComboBox(self.container, 
                                                       values = self.table_number_options,
                                                       state='readonly')
        self.table_number_dropdown.set(self.table_number_options[0])
        self.table_number_dropdown.grid(row=r, column=1, sticky='ew', pady = padding_y, padx=padding_x)

        #### paragraph for price computing
        
        r += 1
        base_price = 0
        self.base_price_var = ctk.StringVar(self, value=f"{self.parent.settings.settings['currency']} {base_price}")
        self.base_price_label = ctk.CTkLabel(self.container, textvariable=self.base_price_var)
        ctk.CTkLabel(self.container, text = 'Base Price').grid(row=r, column=0, sticky='ew', pady = padding_y)
        self.base_price_label.grid(row=r, column = 1, sticky='ew', pady = padding_y, padx=padding_x)


        #### paragraph for informative details

        r = 2
        self.date_picker = CTkDatePicker(self)
        self.date_picker.set_date_format("%d-%m-%Y")
        self.date_picker.date_entry.insert(0, datetime.today().strftime("%d-%m-%Y"))
        self.date_picker.grid(row=r, column=0, sticky='ew', pady = padding_y, padx=padding_x)

        r += 1
        ctk.CTkLabel(self, text = 'NOTES').grid(row=r, column=0, sticky='ew', pady = padding_y, padx=padding_x)
        
        r += 1
        self.invoice_notes = ctk.CTkTextbox(self, width = 220, height=150)  #this width determines the invoice panel width (it's the larger element)
        self.invoice_notes.grid(row=r, column=0, sticky='ew', pady = (padding_y, 8), padx=padding_x)
    
        self.r = r + 1

        self.remainder_button = ctk.CTkButton(
            self,
            text='Open remainder calculator',
            command=self.parent.open_remainder
        )
        self.remainder_button.grid(row=self.r, column=0, sticky='ew', pady=(0, 8), padx=padding_x)

    

    def get_invoice(self):
        price = float(re.search(r"[\d\.]+", self.base_price_var.get()).group())
        if price.is_integer():
            price = int(price)

        tot_discount = 0

        invoice_dict = {
            #'session_id' : self.session_id_var.get(),
            'invoice_id' : self.invoice_id_label.get(),
            'customer_name' : self.customer_name.get().replace(';', ' ').replace(',', ' '),
            'base_price' : price,
            'tot_discounts' : 0,
            'final_price' : price - tot_discount,
            'date' : self.date_picker.date_entry.get(),
            'time' : str(datetime.now().time()),
            'payment_method' :  self.payment_method_dropdown.get(),
            'delivery_service' : self.delivery_dropdown.get(),
            'table_id' : self.table_number_dropdown.get(),
            'notes' : self.invoice_notes.get(0.0, 'end').replace(';', ' ').replace(',', ' ')
        }

        return invoice_dict
    

    def set_invoice(self, invoice_dict):
        self.invoice_id_label.delete(0, 'end')
        self.invoice_id_label.insert(0, str(invoice_dict['invoice_id']).rjust(3, '0'))
        self.customer_name.delete(0, 'end')
        self.customer_name.insert(0, invoice_dict['customer_name'])
        #self.base_price_var.set(f"{self.parent.settings.settings['currency']} {invoice_dict['base_price']}") ##updated by compute_base_price
        self.date_picker.date_entry.delete(0, 'end')
        self.date_picker.date_entry.insert(0, invoice_dict['date'])
        self.payment_method_dropdown.set(invoice_dict['payment_method'])
        self.delivery_dropdown.set(invoice_dict['delivery_service'])
        self.table_number_dropdown.set(str(invoice_dict['table_id']).rjust(2, '0'))
        self.invoice_notes.delete(0.0, 'end')
        self.invoice_notes.insert(0.0, invoice_dict['notes'])


    def clear(self):
        '''resets the fields of the invoice panel'''
        self.invoice_id_label.delete(0, 'end')
        self.invoice_id_label.insert(0, str(self.parent.dc.next_invoice_id()))

        self.customer_name.delete(0, 'end')

        self.payment_method_dropdown.set(self.payment_options[0])

        self.table_number_dropdown.set(self.table_number_options[0])

        self.delivery_dropdown.set(self.delivery_options[0])

        self.date_picker.date_entry.delete(0, 'end')
        self.date_picker.date_entry.insert(0, datetime.today().strftime("%d-%m-%Y"))

        self.invoice_notes.delete(0.0, 'end')
