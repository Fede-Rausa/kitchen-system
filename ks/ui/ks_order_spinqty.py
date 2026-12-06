from ks.ctk_items.ctk_spinbox import CTkSpinbox
import customtkinter as ctk
import polars as pl
import numpy as np

class order_spinbox_panel(ctk.CTkScrollableFrame):
    def __init__(self, parent):
        super().__init__(parent)

        self.parent = parent.parent
        self.prices = self.parent.dc.get_prices_of_products()
        self.catcolors = self.parent.dc.get_colors_of_categories()
        self.products = self.prices.keys()
        self.categories = self.catcolors.keys()
        self.catprods = self.parent.dc.get_products_of_categories()

        self.colors_by_cat = False
        self.palette2 = False

        self.create_widgets()


    def create_widgets(self):
        self.spinboxes = {}
        
        max_col = self.parent.settings.settings['register_columns']
        
        # 1. Creazione dei frame per le 3 colonne principali
        col_frames = []
        for i in range(max_col):
            new_column = ctk.CTkFrame(self)
            #ctk.CTkLabel(new_column, text=f'Colonna {i}', font=("Arial", 14, "bold")).grid(row=0, column=0, padx=5, pady=5, sticky="ew")
            col_frames.append(new_column)

        # 2. Calcolo della numerosità di ciascun gruppo (categoria)
        cat_counts = {cat: len(self.catprods[cat]) for cat in self.categories}

        # 3. Ordinamento delle categorie dalla più grande alla più piccola (Greedy bin packing)
        sorted_categories = sorted(self.categories, key=lambda c: cat_counts[c], reverse=True)

        # 4. Assegnazione dinamica di ciascun gruppo alla colonna con meno elementi
        col_element_counts = [0] * max_col
        col_row_counts = [0] * max_col
        cat_col_id = {}
        
        for category in sorted_categories:
            target_col = col_element_counts.index(min(col_element_counts))
            cat_col_id[category] = target_col
            col_element_counts[target_col] += cat_counts[category]

        # 5. Creazione effettiva dei componenti grafici
        for category in self.categories:
            col_idx = cat_col_id[category]
            
            catframe = ctk.CTkFrame(col_frames[col_idx])
            catframe.grid_columnconfigure(0, weight=1)
            catframe.grid(
                row=col_row_counts[col_idx], 
                column=0, 
                padx=5, 
                pady=5, 
                sticky="ew"
            )
            col_row_counts[col_idx] += 1

            # Etichetta del gruppo/categoria
            label = ctk.CTkLabel(catframe, text=category, font=("Arial", 12, "bold"))
            label.grid(row=0, column=0, padx=5, pady=2, sticky="ew")

            # Aggiunta dei prodotti interni al gruppo
            catprod = self.catprods[category]
            prod_id = 1
            for product in catprod:
                self.add_product_spinbox(catframe, category, product, prod_id)
                prod_id += 1
        
        # 6. Posizionamento finale delle colonne nella finestra principale
        for i in range(max_col):
            self.grid_columnconfigure(i, weight=1)
            #col_frames[i].grid_columnconfigure(0, weight=1)
            col_frames[i].grid(row=0, column=i, padx=5, pady=5, sticky="nsew")




    def add_product_spinbox(self, catframe, category, product, prod_id):
            name = f"{product} - {self.parent.settings.settings['currency']} {self.prices[product]}"
            spinbox = CTkSpinbox(catframe, 
                                callback_fun = self.update_price,
                                text = name,
                                value = 0, 
                                min_value = 0, 
                                max_value = 200,
                                step_value = 1,
                                sep = ' : '
                                )
            if self.parent.settings.settings['color_by_category']:
                spinbox.plusq.configure(fg_color = self.catcolors[category])
                spinbox.minusq.configure(fg_color = self.catcolors[category])
            elif self.parent.settings.settings['vintage_palette']:
                spinbox.plusq.configure(fg_color = "#16b90d")
                spinbox.minusq.configure(fg_color = '#ff2c01')
            else:
                spinbox.plusq.configure(fg_color = "#73de6d")
                spinbox.minusq.configure(fg_color = "#e7a84a")
            spinbox.grid(row=prod_id, column=0, padx=4, pady=1, sticky="ew")
            self.spinboxes[product] = spinbox


    def get_order(self):
        order_dict = {}
        for product, spinbox in self.spinboxes.items():
            order_dict[product] = spinbox.get()

        return order_dict
        #print(order_dict)


    def set_order(self, order_dict):
        for product in self.spinboxes:
                self.spinboxes[product].reset()
        for order in order_dict:
            product = order['prod_name']
            qty = order['qty']
            if product in self.spinboxes:
                self.spinboxes[product].set(qty)

    def update_price(self):
        self.parent.compute_base_price()


    def clear(self):
        for product, spinbox in self.spinboxes.items():
            spinbox.reset()

