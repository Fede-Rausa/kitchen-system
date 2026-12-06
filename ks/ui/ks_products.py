from pathlib import Path
import customtkinter as ctk
from ks.ctk_items.ctk_itemlist import ItemListWidget
from ks.ctk_items.ctk_spinbox import CTkSpinbox
from CTkColorPicker import AskColor
import polars as pl
from ks.datacenter.paths_names import get_paths
from CTkMessagebox import CTkMessagebox


def _normalize_bool(value):
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return False




class products(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        
        self.file_path = get_paths()
        self.get_tags_from_categories()
        self.viewtab = ctk.CTkTabview(self)
        self.viewtab.grid(row=0, column=0, padx=0, pady=0, sticky='nsew')

        self.viewtab.add('products')
        self.viewtab.add('categories')
        self.viewtab.add('ingredients')
        self.viewtab.add('recipes')

        products_tab = self.viewtab.tab('products')
        categories_tab = self.viewtab.tab('categories')
        ing_tab = self.viewtab.tab('ingredients')
        recipes_tab = self.viewtab.tab('recipes')

        products_tab.grid_columnconfigure(0, weight=1)
        products_tab.grid_rowconfigure(0, weight=1)
        categories_tab.grid_columnconfigure(0, weight=1)
        categories_tab.grid_rowconfigure(0, weight=1)
        ing_tab.grid_columnconfigure(0, weight=1)
        ing_tab.grid_rowconfigure(0, weight=1)
        recipes_tab.grid_columnconfigure(0, weight=1)
        recipes_tab.grid_rowconfigure(0, weight=1)

        self.itemlist = ItemListWidget(
            products_tab,
            prod_row,
            item_name='product',
            default_widget_args={'tags': self.tags, 'is_active': True},
            initial_data=self.load_table_rows(self.file_path['csv_products'])
        )
        self.itemlist.grid(row=0, column=0, sticky='nsew')

        self.itemlist_cats = ItemListWidget(
            categories_tab,
            cat_row,
            item_name='category',
            default_widget_args={'tags': self.tags, 'is_active': True},
            initial_data=self.load_table_rows(self.file_path['csv_cats'])
        )
        self.itemlist_cats.grid(row=0, column=0, sticky='nsew')


        self.itemlist_ings = ItemListWidget(
            ing_tab,
            ing_row,
            item_name='ingredient',
            default_widget_args={'tags': self.tags, 'is_active': True},
            initial_data=self.load_table_rows(self.file_path['csv_ing'])
        )
        self.itemlist_ings.grid(row=0, column=0, sticky='nsew')

        self.itemlist_recipes = ItemListWidget(
            recipes_tab,
            recipe_row,
            item_name='recipe',
            default_widget_args={
                'product_options': self.get_column_values(self.file_path['csv_products'], 'name'),
                'ingredient_options': self.get_column_values(self.file_path['csv_ing'], 'ingname'),
                'ingredient_units': self.get_ingredient_units(self.file_path['csv_ing']),
            },
            initial_data=self.load_table_rows(self.file_path['csv_recipes'])
        )
        self.itemlist_recipes.grid(row=0, column=0, sticky='nsew')

        buttons_below = ctk.CTkFrame(products_tab)
        buttons_below.grid(row=1, column=0, sticky='ew')
        clear_button = ctk.CTkButton(buttons_below, text='refresh products', command=self.refresh_products)
        clear_button.grid(row=0, column = 0, padx=5, sticky='ew')
        confirm_button = ctk.CTkButton(buttons_below, text='save products', 
        command = lambda a = self.itemlist, b = self.file_path['csv_products']: self.itemlist_to_table(a, b))
        confirm_button.grid(row = 0, column = 1, sticky='ew')

        buttons_below2 = ctk.CTkFrame(categories_tab)
        buttons_below2.grid(row=1, column=0, sticky='ew')
        clear_button2 = ctk.CTkButton(buttons_below2, text='refresh categories', command=self.refresh_categories)
        clear_button2.grid(row=0, column = 0, padx=5, sticky='ew')
        confirm_button2 = ctk.CTkButton(buttons_below2, text='save categories', 
        command = lambda a = self.itemlist_cats, b = self.file_path['csv_cats']: self.itemlist_to_table(a, b))
        confirm_button2.grid(row = 0, column = 1, sticky='ew')

        buttons_below3 = ctk.CTkFrame(ing_tab)
        buttons_below3.grid(row=1, column=0, sticky='ew')
        clear_button3 = ctk.CTkButton(buttons_below3, text='refresh ingredients', command=self.refresh_ingredients)
        clear_button3.grid(row=0, column = 0, padx=5, sticky='ew')
        confirm_button3 = ctk.CTkButton(buttons_below3, text='save ingredients', 
        command = lambda a = self.itemlist_ings, b = self.file_path['csv_ing']: self.itemlist_to_table(a, b))
        confirm_button3.grid(row = 0, column = 1, sticky='ew')

        buttons_below4 = ctk.CTkFrame(recipes_tab)
        buttons_below4.grid(row=1, column=0, sticky='ew')
        clear_button4 = ctk.CTkButton(buttons_below4, text='refresh recipes', command=self.refresh_recipes)
        clear_button4.grid(row=0, column=0, padx=5, sticky='ew')
        confirm_button4 = ctk.CTkButton(buttons_below4, text='save recipes',
        command=lambda a=self.itemlist_recipes, b=self.file_path['csv_recipes']: self.itemlist_to_table(a, b))
        confirm_button4.grid(row=0, column=1, sticky='ew')

    def get_products(self):
        data = self.itemlist.get_data()
        for d in data:
            print(d)

    def refresh_products(self):
        self.get_tags_from_categories()
        self.itemlist.default_widget_args['tags'] = self.tags
        self.itemlist.refresh_from_data(self.load_table_rows(self.file_path['csv_products']))

    def get_tags_from_categories(self):
        tagsdata = self.load_table_rows(self.file_path['csv_cats'])
        if len(tagsdata) > 0:
            self.tags = [t['catname'] for t in tagsdata]
        else:
            self.tags = ['electronics', 'food', 'color']

    def get_categories(self):
        data = self.itemlist_cats.get_data()
        for d in data:
            print(d)

    def refresh_categories(self):
        self.itemlist_cats.refresh_from_data(self.load_table_rows(self.file_path['csv_cats']))

    def get_ingredients(self):
        data = self.itemlist_ings.get_data()
        for d in data:
            print(d)

    def refresh_ingredients(self):
        self.itemlist_ings.refresh_from_data(self.load_table_rows(self.file_path['csv_ing']))

    def get_recipes(self):
        data = self.itemlist_recipes.get_data()
        for d in data:
            print(d)

    def refresh_recipes(self):
        self.itemlist_recipes.default_widget_args['ingredient_options'] = self.get_column_values(self.file_path['csv_ing'], 'ingname')
        self.itemlist_recipes.default_widget_args['ingredient_units'] = self.get_ingredient_units(self.file_path['csv_ing'])
        self.itemlist_recipes.refresh_from_data(self.load_table_rows(self.file_path['csv_recipes']))

    def get_column_values(self, pathname, column_name):
        rows = self.load_table_rows(pathname)
        values = []
        for row in rows:
            value = row.get(column_name)
            if value is not None and value != '':
                values.append(str(value))
        return values

    def get_ingredient_units(self, pathname):
        rows = self.load_table_rows(pathname)
        units = {}
        for row in rows:
            name = row.get('ingname')
            unit = row.get('unitmeasure')
            if name is not None and name != '':
                units[str(name)] = '' if unit is None else str(unit)
        return units

    def itemlist_to_table(self, itemlist, pathname):
        try:
            list_dict = itemlist.get_data()
            #print(list_dict)
            tab = pl.DataFrame(list_dict)
            #print(tab.head())
            tab.write_csv(pathname, 
                          separator=';')
        except Exception as e:
            #print(e)
            CTkMessagebox(self, title='error', message=e, icon = 'cancel')


    def load_table_rows(self, pathname):
        try:
            path = Path(pathname)
            if not path.exists() or path.stat().st_size == 0:
                return []

            dataframe = pl.read_csv(path, separator=';')
            return dataframe.to_dicts()
        except Exception as e:
            #print(e)
            CTkMessagebox(self, title='error', message=e, icon = 'cancel')




class cat_row(ctk.CTkFrame):
    def __init__(self, master, widget_args):
        super().__init__(master)

        self.catname = widget_args.get('catname', None)
        self.color = widget_args.get('color', None)
        self.macrocat = widget_args.get('macrocatname', None)

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.entry = ctk.CTkEntry(self, placeholder_text="Category Tag")
        self.entry.pack(side="left", fill="x", expand=True, padx=5, pady=5)
        if self.catname:
            self.entry.insert(0, self.catname)

        if not self.color:
            self.color = '#3B8ED0'
        self.button = ctk.CTkButton(master=self, text="CHOOSE COLOR", text_color="black", command=self.ask_color)
        self.button.pack(side="left", fill="x", expand=True, padx=5, pady=5)
        self.button.configure(fg_color=self.color)

    def ask_color(self):
        pick_color = AskColor(initial_color=self.color) # open the color picker
        color = pick_color.get() # get the color string
        self.button.configure(fg_color=color)
        self.color = color

    def get(self):
        return {'catname' : self.entry.get(), 'color' : self.color}



class ing_row(ctk.CTkFrame):
    def __init__(self, master, widget_args):
        super().__init__(master)

        self.ingname = widget_args.get('ingname', None)
        self.unitprice = widget_args.get('unitprice', None)
        self.unitmeasure = widget_args.get('unitmeasure', None)
        self.unitkcal = widget_args.get('unitkcal', None)

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text='unit price', height=15).grid(row=0, column=1, padx=0, pady=0)
        ctk.CTkLabel(self, text='measure', height=15).grid(row=0, column=2, padx=0, pady=0)
        ctk.CTkLabel(self, text='kcal / unit', height=15).grid(row=0, column=3, padx=0, pady=0)

        self.entry = ctk.CTkEntry(self, placeholder_text='Ingredient Name')
        self.entry.grid(row=1, column=0, sticky='news')
        if self.ingname:
            self.entry.insert(0, self.ingname)

        self.spinprice = CTkSpinbox(
            self,
            text='',
            sep='€',
            min_value=0,
            max_value=10000,
            value=self.unitprice if self.unitprice is not None else 0.0,
            step_value=0.10,
        )
        self.spinprice.grid(row=1, column=1, padx=0, pady=0)

        self.measure_options = ['g', 'Kg', 'L', 'ml', 'package', 'barrel', 'box']
        self.dropdown = ctk.CTkComboBox(
            self,
            values=self.measure_options,
            state='readonly',
            width=120,
        )
        self.dropdown.grid(row=1, column=2, padx=0, pady=0)
        if self.unitmeasure in self.measure_options:
            self.dropdown.set(self.unitmeasure)
        else:
            self.dropdown.set(self.measure_options[0])

        self.spinkcal = CTkSpinbox(
            self,
            text='',
            sep='',
            min_value=0,
            max_value=100000,
            value=self.unitkcal if self.unitkcal is not None else 0,
            step_value=1,
        )
        self.spinkcal.grid(row=1, column=3, padx=0, pady=0)

    def get(self):
        return {
            'ingname': self.entry.get(),
            'unitprice': self.spinprice.get(),
            'unitmeasure': self.dropdown.get(),
            'unitkcal': self.spinkcal.get(),
        }



class recipe_row(ctk.CTkFrame):
    last_product_selection = None
    last_ingredient_selection = None

    def __init__(self, master, widget_args):
        super().__init__(master)

        self.product = widget_args.get('product', None)
        self.ingredient = widget_args.get('ingredient', None)
        self.unit_measure = widget_args.get('unitMeasure', None)
        self.qty = widget_args.get('qty', None)

        self.product_options = [str(value) for value in (widget_args.get('product_options') or [])]
        self.ingredient_options = [str(value) for value in (widget_args.get('ingredient_options') or [])]
        self.ingredient_units = {
            str(key): '' if value is None else str(value)
            for key, value in (widget_args.get('ingredient_units') or {}).items()
        }

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text='product', height=15).grid(row=0, column=0, padx=0, pady=0)
        ctk.CTkLabel(self, text='ingredient', height=15).grid(row=0, column=1, padx=0, pady=0)
        ctk.CTkLabel(self, text='unit', height=15).grid(row=0, column=2, padx=0, pady=0)
        ctk.CTkLabel(self, text='qty', height=15).grid(row=0, column=3, padx=0, pady=0)

        self.product_dropdown = ctk.CTkComboBox(
            self,
            values=self.product_options,
            state='readonly',
            width=180,
            command=self._on_product_select,
        )
        self.product_dropdown.grid(row=1, column=0, padx=4, pady=4)
        self.product_dropdown.set(self._resolve_initial_value(self.product, recipe_row.last_product_selection, self.product_options))

        self.ingredient_dropdown = ctk.CTkComboBox(
            self,
            values=self.ingredient_options,
            state='readonly',
            width=180,
            command=self._on_ingredient_select,
        )
        self.ingredient_dropdown.grid(row=1, column=1, padx=4, pady=4)
        self.ingredient_dropdown.set(self._resolve_initial_value(self.ingredient, recipe_row.last_ingredient_selection, self.ingredient_options))

        self.unit_label = ctk.CTkLabel(self, text='', width=110)
        self.unit_label.grid(row=1, column=2, padx=4, pady=4)
        self._update_unit_label(self.ingredient_dropdown.get())

        self.qty_spinbox = CTkSpinbox(
            self,
            text='',
            sep='',
            min_value=0,
            max_value=100000,
            value=self.qty if self.qty is not None else 0.0,
            step_value=0.10,
        )
        self.qty_spinbox.grid(row=1, column=3, padx=4, pady=4)

    def _resolve_initial_value(self, current_value, fallback_value, options):
        if current_value in options:
            return current_value
        if fallback_value in options:
            return fallback_value
        if options:
            return options[0]
        return ''

    def _on_product_select(self, value):
        if value:
            recipe_row.last_product_selection = value

    def _on_ingredient_select(self, value):
        if value:
            recipe_row.last_ingredient_selection = value
            self._update_unit_label(value)

    def _update_unit_label(self, ingredient_name):
        unit = self.ingredient_units.get(ingredient_name, self.unit_measure or '')
        self.unit_label.configure(text=unit)

    def get(self):
        return {
            'product': self.product_dropdown.get(),
            'ingredient': self.ingredient_dropdown.get(),
            'unitMeasure': self.unit_label.cget('text'),
            'qty': self.qty_spinbox.get(),
        }


class prod_row(ctk.CTkFrame):
    def __init__(self, master, widget_args):
        super().__init__(master)

        self.name = widget_args.get('name', None)
        self.price = widget_args.get('price', None)
        self.category = widget_args.get('category', None)
        self.tags = widget_args.get('tags', None)
        self.is_active = widget_args.get('is_active', None)

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text='price', height=15).grid(row=0, column=1, padx=0, pady=0)
        ctk.CTkLabel(self, text='category', height=15).grid(row=0, column=2, padx=0, pady=0)
        ctk.CTkLabel(self, text='is active', height=15).grid(row=0, column=3, padx=0, pady=0)

        # 1. Text Entry for Product Name
        self.entry = ctk.CTkEntry(self, placeholder_text="Product Name")
        #self.entry.pack(side="left", fill="x",expand=True, padx=5, pady=5)
        self.entry.grid(row=1, column=0, sticky='news')
        if self.name is not None:
            self.entry.insert(0, self.name)

        # 2. spinbox for price
        self.spinprice = CTkSpinbox(self, text='', sep='€', min_value=0,
                                    max_value=1000, value=self.price if self.price is not None else 2.50, step_value=0.10)
        self.spinprice.grid(row=1, column=1, padx=0, pady=0)
        #self.spinprice.pack(side="left", fill="x", padx=1, pady=5)

        # 3. Dropdown (Combobox) for Tags
        available_tags = self.tags
        self.dropdown = ctk.CTkComboBox(self, values=available_tags, 
                                        state="readonly", width=150)
        #self.dropdown.pack(side="left", padx=5, pady=5)
        self.dropdown.grid(row=1, column=2, padx=0, pady=0)
        if available_tags:
            if self.category in available_tags:
                self.dropdown.set(self.category)
            else:
                self.dropdown.set(available_tags[0]) # Set default selection

        # 4. switch
        self.toggle_switch = ctk.CTkSwitch(self, text='')
        self.toggle_switch.grid(row=1, column=3, padx=0, pady=0)
        #self.toggle_switch.pack(side="left", fill="x", padx=5, pady=5)
        if self.is_active is not None:
            if _normalize_bool(self.is_active):
                self.toggle_switch.select()
            else:
                self.toggle_switch.deselect()

    def get(self):
        return {'name' : self.entry.get(),
                'is_active' : self.toggle_switch.get(),
                'category' : self.dropdown.get(),
                'price' : self.spinprice.get()}